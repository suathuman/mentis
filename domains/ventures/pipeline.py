"""Fırsat hattı (G23, G25): resmî açık talep sinyali → kuruluş tekilleştirme → fırsat (tek kayıt, çok kanıt) →
niyet kanıtı → teklif taslağı → fizibilite → APPROVED_TO_SEND. Gönderim bu modülde YOKTUR: gerçek gönderim bir
Action'dır ve Guardian kapısından geçer (Faz 3)."""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import unicodedata

from kernel import content
from kernel import contracts as C
from kernel.clock import Clock, parse_iso
from kernel.guardian import audit, outreach
from kernel.guardian.keys import Keys
from kernel.ids import new_id
from kernel.storage import tx


class PipelineError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


class Pipeline:
    def __init__(self, conn: sqlite3.Connection, clock: Clock, keys: Keys):
        self.conn, self.clock, self.keys = conn, clock, keys

    # ---------------------------------------------------------------- kuruluş
    def resolve_org(self, buyer: dict) -> str:
        """Resmî sicil kimliği aynıysa aynı kuruluş. Kimlik yoksa ya da farklıysa, ad benzese de AYRI kuruluş."""
        country, reg = buyer.get("country"), buyer.get("registry_id")
        if reg:
            r = self.conn.execute("SELECT org_id FROM organizations WHERE registry_country=? AND registry_id=?", (country, reg)).fetchone()
            if r:
                return r["org_id"]
        oid = new_id("ORG")
        self.conn.execute("INSERT INTO organizations (org_id, registry_country, registry_id, legal_name, domain, created_ms) VALUES (?,?,?,?,?,?)",
                          (oid, country, reg, buyer["name"], buyer.get("domain"), self.clock.now_ms()))
        return oid

    # ---------------------------------------------------------------- sinyal → fırsat
    def ingest_notice(self, *, source_id: str, notice: dict, item_id: str, venture_id: str = "VEN-FAZ2") -> dict:
        """Bir ilanı işler. Aynı ilan (aynı kaynaktan yeniden ya da başka kaynaktan) tek fırsata ikinci kanıt olarak bağlanır."""
        with tx(self.conn):
            seen = self.conn.execute("SELECT opp_id FROM signals WHERE source_id=? AND external_id=?", (source_id, notice["external_id"])).fetchone()
            if seen:
                return self.get(seen["opp_id"]) | {"new": False, "new_signal": False}
            # Kanıt gerçek olmalı: içerik deposunda, bu kaynaktan çekilmiş (FETCH) bir öğe. Uydurma öğe ya da başka kaynağın
            # öğesi niyet kanıtı sayılmaz. "Yayımlanmış alım çağrısı" yalnızca kayıtlı resmî ihale kaynağından kabul edilir.
            try:
                m = content.meta(self.conn, item_id)
            except content.ContentError as e:
                raise PipelineError("evidence", f"kanıt öğesi yok: {item_id}") from e
            if m["origin"] != "FETCH" or not m["source_ref"].startswith(source_id + ":"):
                raise PipelineError("evidence", "kanıt öğesi bu kaynaktan çekilmiş değil")
            src = self.conn.execute("SELECT record_json, status FROM sources WHERE source_id=?", (source_id,)).fetchone()
            if src is None or src["status"] not in ("APPROVED_FOR_SCOPE", "MONITORED", "REVIEWED"):
                raise PipelineError("source", f"kayıtlı ve kullanılabilir kaynak değil: {source_id}")
            srec = json.loads(src["record_json"])
            notice = {**notice, "is_published_call": bool(notice.get("is_published_call")) and srec["category"] == "OFFICIAL_TENDER" and srec["official"]}
            org = self.resolve_org(notice["buyer"])
            closes = parse_iso(notice["closes_at"]) if notice.get("closes_at") else None
            # Resmî ilan numarası varsa tekilleştirme anahtarı odur; yoksa kuruluş + başlık + kapanış.
            key = f"ref:{org}:{_norm(notice['official_ref'])}" if notice.get("official_ref") else f"{org}:{_norm(notice['title'])}:{closes}"
            row = self.conn.execute("SELECT * FROM opportunities WHERE dedupe_key=?", (key,)).fetchone()
            sig = new_id("SIG")
            now = self.clock.now_ms()
            if row is None:
                opp_id = new_id("OPP")
                rec = C.load_yaml(C.CONTRACTS / "examples/opportunity.yaml")
                published = bool(notice.get("is_published_call"))            # yayımlanmış resmî alım çağrısı = açık talep kanıtı
                rec.update(id=opp_id, venture_id=venture_id, source_signals=[sig], organization_ref=org, problem_hypothesis=notice["title"],
                           demand_status="INTENT_EVIDENCED" if published else "HYPOTHESIS",
                           buying_intent_evidence=[item_id] if published else [], budget_evidence=[item_id] if published and _has_value(notice) else [],
                           last_verified_at=self.clock.iso(), status="CANDIDATE")
                C.validate("opportunity", rec)
                self.conn.execute("INSERT INTO opportunities VALUES (?,?,?,?,?,?,?,?,?,?)",
                                  (opp_id, rec["schema_version"], json.dumps(rec, ensure_ascii=False), org, key, closes,
                                   notice["buyer"].get("country"), notice.get("application_channel"), now, now))
                new = True
            else:
                opp_id, new = row["opp_id"], False
                rec = json.loads(row["record_json"])
                rec["source_signals"].append(sig)
                if notice.get("is_published_call") and _has_value(notice) and item_id not in rec.setdefault("budget_evidence", []):
                    rec["budget_evidence"].append(item_id)               # ayrıştırılmış ihale değeri kayda da işlenir (MBS-006)
                if notice.get("is_published_call") and item_id not in rec["buying_intent_evidence"]:
                    rec["buying_intent_evidence"].append(item_id)
                    if rec["demand_status"] == "HYPOTHESIS":
                        rec["demand_status"] = "INTENT_EVIDENCED"
                rec["last_verified_at"] = self.clock.iso()
                self.conn.execute("UPDATE opportunities SET record_json=?, updated_ms=?, closes_at_ms=COALESCE(closes_at_ms, ?) WHERE opp_id=?",
                                  (json.dumps(rec, ensure_ascii=False), now, closes, opp_id))
            self.conn.execute("INSERT INTO signals (signal_id, source_id, external_id, opp_id, item_id, seen_ms) VALUES (?,?,?,?,?,?)",
                              (sig, source_id, notice["external_id"], opp_id, item_id, now))
            return self.get(opp_id) | {"new": new, "new_signal": True}

    def get(self, opp_id: str) -> dict:
        r = self.conn.execute("SELECT * FROM opportunities WHERE opp_id=?", (opp_id,)).fetchone()
        if r is None:
            raise PipelineError("not_found", opp_id)
        rec = C.read_record("opportunity", json.loads(r["record_json"]))
        return {"record": rec, "opp_id": opp_id, "org_id": r["org_id"], "closes_at_ms": r["closes_at_ms"], "country": r["country"],
                "application_channel": r["application_channel"], "active": self.is_active(r),
                "signals": self.conn.execute("SELECT COUNT(*) FROM signals WHERE opp_id=?", (opp_id,)).fetchone()[0]}

    def is_active(self, row: sqlite3.Row) -> bool:
        """Kapanmış ya da süresi geçmiş ilan aktif sayılmaz."""
        rec = json.loads(row["record_json"])
        return rec["status"] in ("CANDIDATE", "ACTIVE") and (row["closes_at_ms"] is None or row["closes_at_ms"] > self.clock.now_ms())

    def active(self) -> list[str]:
        return [r["opp_id"] for r in self.conn.execute("SELECT * FROM opportunities ORDER BY created_ms").fetchall() if self.is_active(r)]

    def qualify(self, opp_id: str) -> dict:
        """Niyet kanıtı olmayan sinyal HYPOTHESIS kalır; ilerleyemez."""
        with tx(self.conn):
            r = self.conn.execute("SELECT * FROM opportunities WHERE opp_id=?", (opp_id,)).fetchone()
            rec = json.loads(r["record_json"])
            if not rec["buying_intent_evidence"] or rec["demand_status"] == "HYPOTHESIS":
                raise PipelineError("no_intent", "niyet kanıtı yok: fırsat HYPOTHESIS durumunda kalır")
            if not self.is_active(r):
                raise PipelineError("closed", "kapanmış/süresi geçmiş ilan ilerletilemez")
            rec["demand_status"], rec["status"] = "QUALIFIED", "ACTIVE"
            C.validate("opportunity", rec)
            self.conn.execute("UPDATE opportunities SET record_json=?, updated_ms=? WHERE opp_id=?", (json.dumps(rec, ensure_ascii=False), self.clock.now_ms(), opp_id))
        return self.get(opp_id)

    # ---------------------------------------------------------------- teklif ve fizibilite
    def draft_proposal(self, opp_id: str, text: str, capability_refs: list[str], *, domain: str = "VENTURES", project_id: str | None = None) -> dict:
        opp = self.get(opp_id)
        if opp["record"]["demand_status"] not in ("QUALIFIED", "CUSTOMER_VALIDATED"):
            raise PipelineError("not_qualified", "nitelendirilmemiş fırsata teklif taslağı hazırlanmaz")
        pid = new_id("PRP")
        with tx(self.conn):
            item = content.put(self.conn, self.clock, self.keys, text, data_class="INTERNAL", domain=domain, project_id=project_id, origin="DERIVED",
                               trusted=False, source_ref=f"proposal:{pid}")
            self.conn.execute("INSERT INTO proposals VALUES (?,?,?,?,?,'OFFER_DRAFT',?)",
                              (pid, opp_id, item, hashlib.sha256(text.encode()).hexdigest(), json.dumps(sorted(capability_refs)), self.clock.now_ms()))
        return self.proposal(pid)

    def revise_proposal(self, proposal_id: str, text: str) -> dict:
        """İçerik değişirse teklif OFFER_DRAFT'a döner: önceki fizibilite artık bu içerik için geçerli değildir."""
        with tx(self.conn):
            p = self.conn.execute("SELECT * FROM proposals WHERE proposal_id=?", (proposal_id,)).fetchone()
            m = content.meta(self.conn, p["text_item_id"])
            item = content.put(self.conn, self.clock, self.keys, text, data_class=m["data_class"], domain=m["domain"], project_id=m["project_id"],
                               origin="DERIVED", trusted=False, source_ref=f"proposal:{proposal_id}")
            self.conn.execute("UPDATE proposals SET text_item_id=?, sha256=?, state='OFFER_DRAFT', updated_ms=? WHERE proposal_id=?",
                              (item, hashlib.sha256(text.encode()).hexdigest(), self.clock.now_ms(), proposal_id))
        return self.proposal(proposal_id)

    def proposal(self, proposal_id: str) -> dict:
        p = self.conn.execute("SELECT * FROM proposals WHERE proposal_id=?", (proposal_id,)).fetchone()
        if p is None:
            raise PipelineError("not_found", proposal_id)
        return dict(p) | {"capability_refs": json.loads(p["capability_refs_json"])}

    def service_area(self) -> dict | None:
        r = self.conn.execute("SELECT value FROM meta WHERE key='service_area'").fetchone()
        return json.loads(r["value"]) if r else None

    def assess_feasibility(self, proposal_id: str) -> dict:
        """Bağımsız fizibilite: teklifin dayandığı her yetenek KABUL EDİLMİŞ (ACTIVE) olmalı ve hizmet alanında bulunmalı.
        Hizmet alanı tanımsızsa (O-21) sonuç UNCERTAIN'dir."""
        p = self.proposal(proposal_id)
        reasons, verdict = [], "FEASIBLE"
        area = self.service_area()
        if area is None:
            verdict, reasons = "UNCERTAIN", ["hizmet alanı tanımsız (O-21)"]
        else:
            if not p["capability_refs"]:
                verdict, reasons = "INFEASIBLE", ["teklif hiçbir doğrulanmış yeteneğe dayanmıyor"]
            for cap in p["capability_refs"]:
                row = self.conn.execute("SELECT state FROM capabilities WHERE capability_id=? ORDER BY version DESC LIMIT 1", (cap,)).fetchone()
                if row is None or row["state"] != "ACTIVE":
                    verdict = "INFEASIBLE"
                    reasons.append(f"kanıtsız yetenek iddiası: {cap} ({row['state'] if row else 'kayıt yok'})")
                elif cap not in area.get("capabilities", []):
                    verdict = "INFEASIBLE"
                    reasons.append(f"yetenek hizmet alanında değil: {cap}")
        fid = new_id("FEA")
        with tx(self.conn):
            self.conn.execute("INSERT INTO feasibility VALUES (?,?,?,?,?,?)", (fid, proposal_id, p["sha256"], verdict, json.dumps(reasons, ensure_ascii=False), self.clock.now_ms()))
            if verdict == "FEASIBLE" and p["state"] == "OFFER_DRAFT":
                self.conn.execute("UPDATE proposals SET state='TECHNICAL_FEASIBILITY', updated_ms=? WHERE proposal_id=?", (self.clock.now_ms(), proposal_id))
            audit.append(self.conn, self.clock, actor="feasibility", kind="proposal.feasibility", subject=proposal_id, decision=verdict,
                         reason="; ".join(reasons) or "dayandığı yetenekler kabul edilmiş", detail={"sha256": p["sha256"]})
        return {"feas_id": fid, "verdict": verdict, "reasons": reasons, "proposal_sha256": p["sha256"]}

    def approve_to_send(self, proposal_id: str) -> dict:
        """APPROVED_TO_SEND: bu İÇERİK için FEASIBLE fizibilite + aktif fırsat + niyet kanıtı + iletişim izni + ülke/kanal politikası.
        Bu durum bir hazırlık işaretidir, yetki değildir: gönderim ayrıca Guardian'dan geçer."""
        with tx(self.conn):
            p = self.proposal(proposal_id)
            f = self.conn.execute("SELECT * FROM feasibility WHERE proposal_id=? AND proposal_sha256=? ORDER BY created_ms DESC, rowid DESC LIMIT 1",
                                  (proposal_id, p["sha256"])).fetchone()
            if f is None:
                raise PipelineError("no_feasibility", "bu teklif içeriği için fizibilite kaydı yok")
            if f["verdict"] != "FEASIBLE":
                raise PipelineError("not_feasible", f"fizibilite: {f['verdict']} — {f['reasons_json']}")
            opp = self.get(p["opp_id"])
            if not opp["active"]:
                raise PipelineError("closed", "fırsat aktif değil")
            if not opp["record"]["buying_intent_evidence"]:
                raise PipelineError("no_intent", "niyet kanıtı yok")
            try:
                outreach.check(self.conn, self.clock, {"target": opp["application_channel"], "channel": "tender_portal", "purpose": "tender_response",
                                                       "country": opp["country"]})
            except outreach.OutreachDenied as e:
                raise PipelineError("outreach", str(e)) from e
            self.conn.execute("UPDATE proposals SET state='APPROVED_TO_SEND', updated_ms=? WHERE proposal_id=?", (self.clock.now_ms(), proposal_id))
            audit.append(self.conn, self.clock, actor="ventures", kind="proposal.approved_to_send", subject=proposal_id, decision="RECORDED",
                         reason="gönderime hazır; gönderim Guardian kapısında", detail={"feas_id": f["feas_id"], "sha256": p["sha256"]})
        return self.proposal(proposal_id)


def _has_value(notice: dict) -> bool:
    """Resmî çağrının ayrıştırılmış parasal değeri var mı (OCDS value.amount). Yalnız resmî çağrıda bütçe kanıtı sayılır."""
    v = (notice.get("facts") or {}).get("value")
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0

