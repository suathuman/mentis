"""Budget Governor (G06, ADR-032, ADR-042). Rezervasyonun sahibi Guardian; gerçekleşen giderin sahibi Finance Ledger.

Tutarlar tam sayı rappendir (CHF × 100): kayan nokta yok. Rezervasyon tek işlemde (BEGIN IMMEDIATE) tüm üst
düğümlerin kalanını denetler; iki istek aynı kalanı göremez. Bütçe ayı Europe/Zurich takvim ayıdır.
"""
from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from kernel import finance_ledger
from kernel.clock import Clock
from kernel.crashpoints import crashpoint
from kernel.guardian import audit
from kernel.ids import new_id
from kernel.storage import record_always, tx

ZONE = ZoneInfo("Europe/Zurich")
ROOT = "system"


class BudgetError(Exception):
    code = "budget_error"


class BudgetExceeded(BudgetError):
    code = "budget_exceeded"


class ReservationState(BudgetError):
    code = "reservation_state"


def period_of(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, UTC).astimezone(ZONE).strftime("%Y-%m")


def path_for(owner_domain: str, project_id: str, task_id: str) -> str:
    return f"{ROOT}/domain:{owner_domain}/project:{project_id}/task:{task_id}"


def _ancestors(path: str) -> list[str]:
    parts = path.split("/")
    return ["/".join(parts[:i]) for i in range(1, len(parts) + 1)]


class Budget:
    def __init__(self, conn: sqlite3.Connection, clock: Clock):
        self.conn, self.clock = conn, clock

    # ---- sınırlar ----
    def set_limit(self, path: str, limit_rappen: int | None) -> None:
        """Yalnızca kontrol düzlemi (R4) ve ilk kurulum çağırır."""
        self.conn.execute("INSERT INTO budget_nodes (path, limit_rappen, updated_ms) VALUES (?,?,?) "
                          "ON CONFLICT(path) DO UPDATE SET limit_rappen=excluded.limit_rappen, updated_ms=excluded.updated_ms",
                          (path, limit_rappen, self.clock.now_ms()))

    def limit(self, path: str) -> int | None:
        r = self.conn.execute("SELECT limit_rappen FROM budget_nodes WHERE path=?", (path,)).fetchone()
        return r["limit_rappen"] if r else None

    def used(self, path: str, period: str) -> int:
        """Düğümün ve altının bu dönemdeki yükü: geçerli rezervasyonlar + kesinleşmiş harcama."""
        now = self.clock.now_ms()
        r = self.conn.execute(
            "SELECT COALESCE(SUM(CASE WHEN state='HELD' AND (pinned=1 OR expires_ms>?) THEN amount_rappen "
            "WHEN state='SETTLED' THEN spent_rappen ELSE 0 END),0) FROM reservations "
            "WHERE period=? AND (path=? OR substr(path,1,?)=?)", (now, period, path, len(path) + 1, path + "/")).fetchone()
        return r[0]

    # ---- rezervasyon ----
    def reserve(self, path: str, amount_rappen: int, *, ttl_ms: int, action_id: str | None = None,
                kind: str = "VARIABLE", pinned: bool = False, period: str | None = None) -> str:
        if isinstance(amount_rappen, bool) or not isinstance(amount_rappen, int) or amount_rappen < 0:
            raise BudgetError("tutar negatif olmayan tam sayı rappen olmalı")
        now = self.clock.now_ms()
        period = period or period_of(now)
        with tx(self.conn):
            if self.limit(ROOT) is None:
                raise BudgetError("kök sınır tanımlı değil; fail closed")
            # Korunmuş alana ayrılmış bütçe payı başka alana rezerve edilemez (G39-S2).
            parts = path.split("/")
            own = parts[1][7:] if len(parts) > 1 and parts[1].startswith("domain:") else None
            for a in self.conn.execute("SELECT * FROM allocations WHERE reserved_budget_rappen>0").fetchall():
                if a["domain"] == own:
                    continue
                unused = max(0, a["reserved_budget_rappen"] - self.used(f"{ROOT}/domain:{a['domain']}", period))
                if self.used(ROOT, period) + amount_rappen > self.limit(ROOT) - unused:
                    raise BudgetExceeded(f"{a['domain']} alanına ayrılmış pay ({unused} rappen kullanılmamış) başka alana verilemez")
            for node in _ancestors(path):
                lim = self.limit(node)
                if lim is not None and self.used(node, period) + amount_rappen > lim:
                    raise BudgetExceeded(f"{node}: sınır {lim} rappen; istenen {amount_rappen}, kullanılan {self.used(node, period)}")
            rid = new_id("RES")
            self.conn.execute("INSERT INTO reservations (reservation_id, path, period, kind, amount_rappen, state, pinned, "
                              "expires_ms, action_id, created_ms) VALUES (?,?,?,?,?,'HELD',?,?,?,?)",
                              (rid, path, period, kind, amount_rappen, int(pinned), now + ttl_ms, action_id, now))
            crashpoint("budget.reserve.before_commit")
        crashpoint("budget.reserve.after_commit")
        return rid

    def _held(self, rid: str) -> sqlite3.Row:
        r = self.conn.execute("SELECT * FROM reservations WHERE reservation_id=?", (rid,)).fetchone()
        if r is None:
            raise ReservationState(f"rezervasyon yok: {rid}")
        if r["state"] != "HELD" or (not r["pinned"] and r["expires_ms"] <= self.clock.now_ms()):
            raise ReservationState(f"rezervasyon geçerli değil: {rid} ({r['state']})")
        return r

    def pin(self, rid: str) -> None:
        """Gönderim başlarken: süre dolsa da rezervasyon mutabakata kadar tutulur (harcama gerçekleşmiş olabilir)."""
        with tx(self.conn):
            self._held(rid)
            self.conn.execute("UPDATE reservations SET pinned=1 WHERE reservation_id=?", (rid,))

    def charge(self, rid: str, amount_rappen: int) -> int:
        """İş sürerken harcama işler. Rezervasyonu aşan harcama durdurulur."""
        with tx(self.conn):
            r = self._held(rid)
            if r["spent_rappen"] + amount_rappen > r["amount_rappen"]:
                clock, detail = self.clock, {"reserved": r["amount_rappen"], "spent": r["spent_rappen"], "wanted": amount_rappen}
                record_always(self.conn, lambda c: audit.append(
                    c, clock, actor="budget", kind="budget.charge", subject=rid, decision="DENY",
                    reason="rezervasyonu aşan harcama durduruldu", detail=detail))
                raise BudgetExceeded(f"rezervasyon {r['amount_rappen']} rappen; harcanan {r['spent_rappen']}, istenen +{amount_rappen}")
            self.conn.execute("UPDATE reservations SET spent_rappen=spent_rappen+? WHERE reservation_id=?", (amount_rappen, rid))
            return r["spent_rappen"] + amount_rappen

    def settle(self, rid: str, actual_rappen: int | None = None, *, description: str = "") -> int:
        """Gerçek maliyetle kapatır: fark serbest kalır, gider Finance Ledger'a bir kez yazılır."""
        with tx(self.conn):
            r = self._held(rid)
            actual = r["spent_rappen"] if actual_rappen is None else actual_rappen
            if actual > r["amount_rappen"]:
                raise BudgetExceeded(f"gerçek maliyet {actual} rezervasyonu {r['amount_rappen']} aşıyor")
            self.conn.execute("UPDATE reservations SET state='SETTLED', spent_rappen=? WHERE reservation_id=?", (actual, rid))
            if actual > 0:
                finance_ledger.record_expense(self.conn, self.clock, period=r["period"], path=r["path"], amount_rappen=actual,
                                              reservation_id=rid, action_id=r["action_id"], description=description or r["kind"])
            return r["amount_rappen"] - actual

    def release(self, rid: str) -> None:
        with tx(self.conn):
            self.conn.execute("UPDATE reservations SET state='RELEASED' WHERE reservation_id=? AND state='HELD'", (rid,))

    def sweep_expired(self) -> int:
        """Süresi dolan ve gönderimi başlamamış rezervasyonlar geri döner (askıda kalmaz)."""
        with tx(self.conn):
            cur = self.conn.execute("UPDATE reservations SET state='EXPIRED' WHERE state='HELD' AND pinned=0 AND expires_ms<=?",
                                    (self.clock.now_ms(),))
            return cur.rowcount

    # ---- dönem ----
    def open_period(self, period: str | None = None) -> dict:
        """Ay başı: sabit giderler rezerve edilir (dönem başına bir kez). Değişken bütçe = kök − sabitler."""
        now = self.clock.now_ms()
        period = period or period_of(now)
        with tx(self.conn):
            for fc in self.conn.execute("SELECT * FROM fixed_costs ORDER BY name").fetchall():
                p = f"{ROOT}/fixed:{fc['name']}"
                if self.conn.execute("SELECT 1 FROM reservations WHERE period=? AND path=? AND kind='FIXED'", (period, p)).fetchone():
                    continue
                self.reserve(p, fc["amount_rappen"], ttl_ms=0, kind="FIXED", pinned=True, period=period)
        return self.status(period)

    def status(self, period: str | None = None) -> dict:
        period = period or period_of(self.clock.now_ms())
        now = self.clock.now_ms()
        q = self.conn.execute(
            "SELECT COALESCE(SUM(CASE WHEN kind='FIXED' AND state IN ('HELD','SETTLED') THEN amount_rappen ELSE 0 END),0) AS fixed, "
            "COALESCE(SUM(CASE WHEN kind='VARIABLE' AND state='HELD' AND (pinned=1 OR expires_ms>?) THEN amount_rappen ELSE 0 END),0) AS held, "
            "COALESCE(SUM(CASE WHEN kind='VARIABLE' AND state='SETTLED' THEN spent_rappen ELSE 0 END),0) AS spent "
            "FROM reservations WHERE period=?", (now, period)).fetchone()
        lim = self.limit(ROOT)
        return {"period": period, "root_limit_rappen": lim, "fixed_rappen": q["fixed"], "variable_budget_rappen": None if lim is None else lim - q["fixed"],
                "reserved_rappen": q["held"], "spent_rappen": q["spent"],
                "available_rappen": None if lim is None else lim - q["fixed"] - q["held"] - q["spent"]}
