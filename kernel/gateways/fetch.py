"""Fetch Gateway (G42, G15; ADR-037). Yalnızca OKUMA amaçlı web erişimi.

- Yalnızca GET. Kimlik bilgisi, çerez, gövde ve özel başlık yoktur: arayüzde bunları taşıyacak alan bile yok.
  Form gönderimi, giriş, POST ve durum değiştiren her istek Fetch değil Action'dır.
- Yalnızca Source Registry'de kullanılabilir durumdaki kaynağın izinli alanlarına ve yol öneklerine gider.
- Yönlendirme izinli alan/önek dışına İZLENMEZ.
- Sorgu metni dışarı çıkan veridir: görevin bulaşma sınıfı × egress matrisi (`fetch_query`) denetlenir.
- Yanıt boyut ve süre sınırlıdır; içerik deposuna GÜVENİLMEYEN veri olarak yazılır.
"""
from __future__ import annotations

import hashlib
import http.client
import ipaddress
import json
import re
import socket
import sqlite3
import ssl
import time
import zlib
from pathlib import Path
from urllib.parse import unquote_plus, urlsplit

from kernel import content, research
from kernel import contracts as C
from kernel.clock import Clock, parse_iso
from kernel.guardian import audit, pdp, registry, risk, stop, taint
from kernel.guardian.budget import Budget, BudgetError, path_for
from kernel.guardian.keys import Keys
from kernel.ids import new_id
from kernel.pulse import Pulse
from kernel.storage import tx

USABLE = ("APPROVED_FOR_SCOPE", "MONITORED", "REVIEWED")
MUST_BE_KNOWN = ("usage_terms_ref", "personal_data_basis", "rate_limit_per_minute", "retention_allowed", "reliability")
MAX_BYTES = 2_000_000
TIMEOUT_S = 10
MAX_REDIRECTS = 3
MAX_URL_CHARS = 2000
TOTAL_DEADLINE_S = 30


def fully_unquote(s: str) -> str:
    """Yüzde-kodlamayı kararlı hâle gelene dek çözer (çift kodlamayla süzgeç atlatılamasın)."""
    for _ in range(5):
        t = unquote_plus(s)
        if t == s:
            break
        s = t
    return s
DATE_TOKEN = re.compile(r"(?<![\d+])(?:19|20)\d{2}([-/.])(?:0[1-9]|1[0-2])(?:\1(?:0[1-9]|[12]\d|3[01]))?(?!\d)")   # yoldaki tarih kişisel veri değildir (MBS-009)
PERSONAL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}|\+?\d[\d ()/-]{8,}\d|\b[A-Z]{2}\d{2}[A-Z0-9 ]{11,30}\b")



def decode_body(headers: dict, body: bytes) -> bytes:
    """Sunucu sıkıştırma isteğe bakmadan uygulayabilir (ör. Stack Exchange API her yanıtı GZIP/DEFLATE gönderir). Açılmış boyut da MAX_BYTES ile
    sınırlıdır (sıkıştırma bombası); bilinmeyen kodlama düz metin sanılmaz, ret edilir."""
    enc = (headers.get("content-encoding") or "identity").strip().lower()
    if enc in ("", "identity"):
        return body
    if enc not in ("gzip", "x-gzip", "deflate"):
        raise FetchError("encoding", f"desteklenmeyen içerik kodlaması: {enc}")
    tries = (16 + zlib.MAX_WBITS,) if enc in ("gzip", "x-gzip") else (zlib.MAX_WBITS, -zlib.MAX_WBITS)   # deflate: zlib sarmalı ya da ham
    for wbits in tries:
        d = zlib.decompressobj(wbits)
        try:
            out = d.decompress(body, MAX_BYTES + 1)
        except zlib.error:
            continue
        if len(out) > MAX_BYTES or d.unconsumed_tail:
            raise FetchError("too_large", f"açılmış yanıt {MAX_BYTES} bayt sınırını aşıyor")
        if not d.eof:
            raise FetchError("encoding", f"{enc} yanıtı yarım (akış tamamlanmadı)")
        return out
    raise FetchError("encoding", f"{enc} yanıtı açılamadı")

class FetchError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _pending(v) -> bool:
    return isinstance(v, str) and v.startswith("PENDING_")


class FetchGateway:
    def __init__(self, conn: sqlite3.Connection, clock: Clock, keys: Keys, pulse: Pulse, home: Path):
        self.conn, self.clock, self.keys, self.pulse, self.home = conn, clock, keys, pulse, Path(home)
        self.budget = Budget(conn, clock)

    # ---------------------------------------------------------------- kaynak kaydı
    def source(self, source_id: str) -> dict | None:
        r = self.conn.execute("SELECT record_json, status FROM sources WHERE source_id=?", (source_id,)).fetchone()
        if r is None:
            return None
        return C.read_record("source", json.loads(r["record_json"])) | {"status": r["status"]}

    def unusable_reason(self, src: dict) -> str | None:
        """Kaydı eksik, süresi geçmiş ya da onaysız kaynak kullanılamaz (G15)."""
        if src["status"] not in USABLE:
            return f"kaynak durumu {src['status']}: kullanılabilir değil"
        missing = [k for k in MUST_BE_KNOWN if _pending(src[k])] + (["cost_model.estimate_chf"] if _pending(src["cost_model"]["estimate_chf"]) else [])
        if src["last_verified_at"] is None:
            missing.append("last_verified_at")
        if missing:
            return f"kaynak kaydı eksik: {missing}"
        if src["auth_mode"] != "NONE":
            return "kimlik gerektiren kaynak Fetch ile okunamaz (Action gerekir)"
        if src["next_review_at"] is not None and parse_iso(src["next_review_at"]) <= self.clock.now_ms():
            return "kaynağın yeniden doğrulama tarihi geçmiş"
        return None

    def set_status(self, source_id: str, status: str, *, actor: str, reason: str) -> None:
        """Karantina/iptal yetki daraltır: onay istemez, denetim kaydına düşer. Yeniden açmak kontrol düzlemi değişikliğidir."""
        if status not in ("QUARANTINED", "REVOKED", "DEPRECATED"):
            raise FetchError("bad_status", "bu yoldan yalnızca karantina, iptal ya da emeklilik yapılır")
        with tx(self.conn):
            self.conn.execute("UPDATE sources SET status=?, status_reason=? WHERE source_id=?", (status, reason, source_id))
            audit.append(self.conn, self.clock, actor=actor, kind="source.status", subject=source_id, decision="RECORDED", reason=reason,
                         detail={"status": status})

    # ---------------------------------------------------------------- denetimler
    def _check_url(self, src: dict, url: str) -> tuple[str, str, str]:
        if len(url) > MAX_URL_CHARS:
            raise FetchError("too_long", f"adres {MAX_URL_CHARS} karakteri aşıyor")
        u = urlsplit(url)
        if u.scheme != src["scheme"]:
            raise FetchError("scheme", f"şema {src['scheme']} olmalı")
        if u.username or u.password or "@" in u.netloc:
            raise FetchError("credentials", "adres kimlik bilgisi taşıyamaz")
        if u.netloc.lower() not in src["allowed_hosts"]:
            raise FetchError("host", f"alan kaynağın kapsamında değil: {u.netloc}")
        path = u.path or "/"
        decoded = fully_unquote(path)
        # Kodlanmış ya da alışılmadık gezinme biçimleri reddedilir: sunucu bunları normalleştirip önekten çıkabilir.
        if decoded != path or any(x in path for x in (";", "\\", "//")) or ".." in decoded.split("/") or "." in decoded.split("/")[1:]:
            raise FetchError("path", f"yol alışılmadık ya da kodlanmış bileşen içeriyor: {path}")
        if not any(path == p or path.startswith(p.rstrip("/") + "/") or (p.endswith("/") and path.startswith(p)) for p in src["path_prefixes"]):
            raise FetchError("path", f"yol kaynağın kapsamında değil: {path}")
        return u.netloc.lower(), path, u.query

    @staticmethod
    def _check_address(host: str) -> None:
        """Alan adı iç ağa çözülüyorsa gidilmez. Kaynak kaydında IP olarak yazılmış adres kullanıcının bilinçli seçimidir."""
        name = host.rsplit(":", 1)[0] if ":" in host else host
        try:
            ipaddress.ip_address(name)
            return
        except ValueError:
            pass
        try:
            infos = socket.getaddrinfo(name, None)
        except OSError as e:
            raise FetchError("dns", f"alan adı çözülemedi: {name}") from e
        for info in infos:
            if not ipaddress.ip_address(info[4][0]).is_global:
                raise FetchError("private_address", f"alan adı genel olmayan bir adrese çözülüyor: {name}")

    def _http_get(self, scheme: str, host: str, path: str, query: str) -> tuple[int, dict, bytes]:
        cls = http.client.HTTPSConnection if scheme == "https" else http.client.HTTPConnection
        kw = {"context": ssl.create_default_context()} if scheme == "https" else {}
        c = cls(host, timeout=TIMEOUT_S, **kw)
        try:
            # Yalnızca zorunlu başlıklar: çerez yok, Authorization yok, Referer yok.
            c.request("GET", path + (f"?{query}" if query else ""), headers={"User-Agent": "mentis-fetch/0.1", "Accept": "*/*"})
            resp = c.getresponse()
            body, deadline = b"", time.monotonic() + TOTAL_DEADLINE_S
            while True:                                      # toplam süre sınırı: damla damla yanıt iş parçacığını tutamaz
                chunk = resp.read(65536)
                if not chunk:
                    break
                body += chunk
                if len(body) > MAX_BYTES:
                    raise FetchError("too_large", f"yanıt {MAX_BYTES} bayt sınırını aşıyor")
                if time.monotonic() > deadline:
                    raise FetchError("too_slow", f"yanıt {TOTAL_DEADLINE_S} saniyede tamamlanmadı")
            headers = {k.lower(): v for k, v in resp.getheaders()}
            return resp.status, headers, decode_body(headers, body)
        finally:
            c.close()

    # ---------------------------------------------------------------- istek
    def get(self, *, task_id: str, worker_id: str, token: int, logical_key: str, source_id: str, url: str) -> dict:
        with tx(self.conn):
            trow = self.pulse._row(task_id)
            self.pulse._check_token(trow, worker_id, token)
            prev = self.conn.execute("SELECT * FROM fetch_log WHERE task_id=? AND logical_key=?", (task_id, logical_key)).fetchone()
            if prev is not None:
                return self._view(prev)
            fetch_id = new_id("FCH")
            policy_version, host, path, query, cls, cost, d = None, None, None, "", taint.of_task(self.conn, task_id), 0, None
            try:
                table = risk.active(self.conn)
                policy_version = table.policy_version
                blocked = stop.blocking(self.conn, task_id=task_id, agent_id=trow["agent_id"], project_id=trow["project_id"], tool=f"fetch.{source_id}")
                if blocked:
                    raise FetchError("stopped", f"durduruldu ({blocked})")
                effects = registry.task_effects(self.conn, task_id)
                if effects is None or "fetch" not in effects:
                    raise FetchError("no_effect", "görevin Guardian kaydında bu etki yok: fetch")
                src = self.source(source_id)
                if src is None:
                    raise FetchError("unknown_source", f"kayıtlı kaynak değil: {source_id}")
                why = self.unusable_reason(src)
                if why:
                    raise FetchError("source_unusable", why)
                task = self.pulse.get_task(task_id)
                sc = src["owner_scope"]
                if sc["domain"] != task["owner_domain"] or (sc["project_id"] is not None and sc["project_id"] != task["project_id"]):
                    raise FetchError("scope", "kaynak bu görevin kapsamında değil")
                host, path, query = self._check_url(src, url)
                rule = json.loads(self.conn.execute("SELECT value FROM meta WHERE key='egress_matrix'").fetchone()["value"])["data"]["matrix"][cls]["fetch_query"]
                if rule not in ("ALLOW", "NO_PERSONAL_DATA"):    # DENY ve tanınmayan her değer: sorgu yok (fail closed)
                    raise FetchError("data_class", f"{cls} veri okumuş görev web sorgusu yapamaz")
                if rule == "NO_PERSONAL_DATA" and PERSONAL.search(DATE_TOKEN.sub(" ", fully_unquote(path + "?" + query))):
                    raise FetchError("personal_data", "sorgu kişisel veri içeriyor")
                self._check_address(host)
                minute_ago = self.clock.now_ms() - 60_000
                n = self.conn.execute("SELECT COUNT(*) FROM fetch_log WHERE source_id=? AND state!='DENIED' AND created_ms>?", (source_id, minute_ago)).fetchone()[0]
                n += self.conn.execute("SELECT COUNT(*) FROM fetch_reservations WHERE source_id=? AND created_ms>?", (source_id, minute_ago)).fetchone()[0]
                if n >= src["rate_limit_per_minute"]:
                    raise FetchError("rate_limit", "kaynağın dakikalık istek sınırı doldu")
                cost = round(src["cost_model"]["estimate_chf"] * 100)
                manifest = {"provider": source_id, "permission_action": "fetch", "external": True, "target_types": ["web_source"],
                            "default_risk_floor": "R1", "reversibility": "REVERSIBLE", "idempotency_support": "NATURAL"}
                facts = {"external": False, "target_ref": None, "irreversible": False, "money": cost > 0, "amount_rappen": cost, "data_class": cls,
                         "first_time_target": False, "recipient_count": 1, "control_plane": False, "entity_binding": False}
                assessment = table.derive(manifest, facts, None)
                d = pdp.decide(action={"operation": {"external_account_ref": "public", "target_ref": f"web:{host}{path}"},
                                       "requested_by": {"agent_id": trow["agent_id"]}}, manifest=manifest, assessment=assessment, task=task,
                               task_effects=effects, permissions=registry.active_permissions(self.conn),
                               usage=registry.permission_usage(self.conn, self.clock.now_ms()), data_class=cls, cost_rappen=cost,
                               now_ms=self.clock.now_ms(), table=table)
                if d.outcome == "ALLOW":
                    try:
                        research.charge(self.conn, self.clock, task_id, cost)   # araştırma koşusu sınırı (G16)
                    except research.LimitReached as e:
                        raise FetchError("research_limit", str(e)) from e
                if d.outcome != "ALLOW":                      # ücretli okuma onay ister; Faz 2'de ücretli kaynak yok
                    raise FetchError("not_authorized", d.reason if d.outcome == "DENY" else f"onay gerekir: {d.reason}")
            except FetchError as e:
                return self._record(fetch_id, trow, logical_key, source_id, host, path, query, cls, "DENIED", f"{e.code}: {e}", policy_version)
            except Exception as e:                           # fail closed
                return self._record(fetch_id, trow, logical_key, source_id, host, path, query, cls, "DENIED",
                                    f"guardian_unavailable: {type(e).__name__}: {e}", policy_version)
            self.conn.execute("INSERT INTO fetch_reservations VALUES (?,?,?)", (fetch_id, source_id, self.clock.now_ms()))   # hız sınırı yarışı
            audit.append(self.conn, self.clock, actor="guardian", kind="fetch.decision", subject=fetch_id, decision="ALLOW", reason=d.reason,
                         policy_version=policy_version, detail={"source_id": source_id, "host": host, "path": path, "query_class": cls})
        # --- ağ çağrısı işlem dışında ---
        t0 = time.monotonic()
        status, body, reason, state = None, b"", "", "DONE"
        try:
            h, p, q = host, path, query
            for _ in range(MAX_REDIRECTS + 1):
                status, headers, body = self._http_get(src["scheme"], h, p, q)
                if status not in (301, 302, 303, 307, 308):
                    break
                loc = urlsplit(headers.get("location", ""))
                nh, np_ = (loc.netloc.lower() or h), (loc.path or "/")
                try:
                    self._check_url(src, f"{src['scheme']}://{nh}{np_}")
                except FetchError:
                    state, reason, body = "FAILED", f"yönlendirme izinli kapsam dışına: izlenmedi ({nh})", b""
                    break
                h, p, q = nh, np_, loc.query
            else:
                state, reason, body = "FAILED", "çok fazla yönlendirme", b""
            if state == "DONE" and not 200 <= status < 300:
                state, reason, body = "FAILED", f"HTTP {status}", b""
        except FetchError as e:
            state, reason = "FAILED", f"{e.code}: {e}"
        except Exception as e:
            state, reason = "FAILED", f"{type(e).__name__}: {e}"
        ms = int((time.monotonic() - t0) * 1000)
        with tx(self.conn):
            item = None
            if state == "DONE":
                task = self.pulse.get_task(task_id)
                item = content.put(self.conn, self.clock, self.keys, body.decode("utf-8", "replace"), data_class=src["result_data_class"],
                                   domain=task["owner_domain"], project_id=trow["project_id"], origin="FETCH", trusted=False,
                                   source_ref=f"{source_id}:{host}{path}")
                if cost:
                    try:
                        rid = self.budget.reserve(path_for(task["owner_domain"], task["project_id"], task_id), cost, ttl_ms=60_000, action_id=fetch_id, pinned=True)
                        self.budget.settle(rid, cost, description=f"fetch {source_id}")
                    except BudgetError:
                        pass
            return self._record(fetch_id, trow, logical_key, source_id, host, path, query, cls, state, reason, None, status, len(body), ms, item, cost)

    def _record(self, fetch_id, trow, logical_key, source_id, host, path, query, cls, state, reason, policy_version,
                status=None, nbytes=None, ms=None, item=None, cost=0) -> dict:
        self.conn.execute("DELETE FROM fetch_reservations WHERE fetch_id=?", (fetch_id,))
        self.conn.execute("INSERT INTO fetch_log VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                          (fetch_id, trow["task_id"], trow["agent_id"], trow["project_id"], logical_key, source_id, host, path,
                           hashlib.sha256((query or "").encode()).hexdigest(), cls, state, status, nbytes, ms, item,
                           cost if state == "DONE" else 0, reason, self.clock.now_ms()))
        if state == "DENIED":
            audit.append(self.conn, self.clock, actor="guardian", kind="fetch.decision", subject=fetch_id, decision="DENY", reason=reason,
                         policy_version=policy_version, detail={"source_id": source_id, "host": host})
        return self._view(self.conn.execute("SELECT * FROM fetch_log WHERE fetch_id=?", (fetch_id,)).fetchone())

    @staticmethod
    def _view(r: sqlite3.Row) -> dict:
        return {"fetch_id": r["fetch_id"], "state": r["state"], "reason": r["reason"], "http_status": r["http_status"], "bytes": r["bytes"],
                "item_id": r["item_id"], "source_id": r["source_id"]}

    def stats(self, source_id: str) -> dict:
        """Kaynak verimi için ham ölçüm (G15-S5): istek, başarı, bayt, maliyet."""
        r = self.conn.execute("SELECT COUNT(*) n, SUM(state='DONE') ok, SUM(state='DENIED') denied, COALESCE(SUM(bytes),0) bytes, "
                              "COALESCE(SUM(cost_rappen),0) cost, COALESCE(AVG(duration_ms),0) avg_ms FROM fetch_log WHERE source_id=?",
                              (source_id,)).fetchone()
        return {"requests": r["n"], "done": r["ok"] or 0, "denied": r["denied"] or 0, "bytes": r["bytes"], "cost_rappen": r["cost"], "avg_ms": round(r["avg_ms"])}
