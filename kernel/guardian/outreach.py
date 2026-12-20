"""Dış iletişim kapısı (G24, G38, I-22). Guardian, dışa iletişim aracının HER çağrısında buraya bakar:
iletişim izni kanıtı ve doğrulanmış ülke/kanal politikası yoksa mesaj gitmez. E-posta adresinin bulunmuş olması
izin değildir. Mevzuat kararını satış ajanı kendi çıkarımıyla üretime koyamaz: politika kaydı yalnızca kullanıcı
onayıyla, kaynağıyla yazılır."""
from __future__ import annotations

import sqlite3

from kernel import content
from kernel.clock import Clock
from kernel.guardian import audit
from kernel.ids import new_id
from kernel.storage import tx

BASES = ("OPT_IN", "EXISTING_RELATIONSHIP", "PUBLIC_TENDER_CHANNEL", "INBOUND_REQUEST")


class OutreachDenied(Exception):
    pass


def norm(contact_ref: str | None) -> str:
    """İletişim başvurusu karşılaştırması biçimden bağımsızdır: boşluk ve büyük/küçük harf farkı ayrı kişi yaratmaz."""
    return " ".join(str(contact_ref or "").split()).lower()


def record_contact_permission(conn: sqlite3.Connection, clock: Clock, *, contact_ref: str, channel: str, purpose: str, basis: str,
                              evidence_item_id: str | None, actor: str) -> str:
    """İletişim izni kaydı. Kanıt (içerik deposunda bir öğe) zorunludur; kanıt model çıktısı olamaz."""
    if basis not in BASES:
        raise OutreachDenied(f"bilinmeyen izin dayanağı: {basis}")
    if not evidence_item_id:
        raise OutreachDenied("izin kanıtı olmadan iletişim izni kaydedilemez")
    m = content.meta(conn, evidence_item_id)
    if m["origin"] == "MODEL":
        raise OutreachDenied("model çıktısı iletişim izni kanıtı olamaz")
    pid = new_id("CPM")
    with tx(conn):
        conn.execute("INSERT INTO contact_permissions (perm_id, contact_ref, channel, purpose, basis, evidence_item_id, recorded_by, granted_ms) "
                     "VALUES (?,?,?,?,?,?,?,?)", (pid, norm(contact_ref), channel, purpose, basis, evidence_item_id, actor, clock.now_ms()))
        audit.append(conn, clock, actor=actor, kind="contact_permission.record", subject=contact_ref, decision="RECORDED", reason=basis,
                     detail={"channel": channel, "purpose": purpose, "evidence_sha256": m["sha256"]})
    return pid


def withdraw(conn: sqlite3.Connection, clock: Clock, contact_ref: str, *, actor: str, channel: str | None = None) -> int:
    """Geri çekme (itiraz, abonelikten çıkma): yetki daraltır, onay istemez; o kişiye sonraki her gönderim reddedilir."""
    with tx(conn):
        q = "UPDATE contact_permissions SET withdrawn_ms=? WHERE contact_ref=? AND withdrawn_ms IS NULL" + (" AND channel=?" if channel else "")
        cur = conn.execute(q, (clock.now_ms(), norm(contact_ref), channel) if channel else (clock.now_ms(), norm(contact_ref)))
        audit.append(conn, clock, actor=actor, kind="contact_permission.withdraw", subject=contact_ref, decision="RECORDED", reason="izin geri çekildi",
                     detail={"rows": cur.rowcount})
        return cur.rowcount


def record_policy(conn: sqlite3.Connection, clock: Clock, p: dict, authority) -> None:
    """Yalnızca kontrol düzlemi değişikliğiyle (kullanıcı onayı) çağrılır."""
    authority.check()
    if not p.get("source_ref"):
        raise OutreachDenied("politika kaydı kaynağı olmadan yazılamaz")
    conn.execute("INSERT INTO compliance_policies (policy_id, country, channel, allowed, rule_summary, source_ref, verified_ms, review_at_ms, approved_by) "
                 "VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(country, channel) DO UPDATE SET allowed=excluded.allowed, rule_summary=excluded.rule_summary, "
                 "source_ref=excluded.source_ref, verified_ms=excluded.verified_ms, review_at_ms=excluded.review_at_ms, approved_by=excluded.approved_by",
                 (new_id("POL"), p["country"], p["channel"], int(p["allowed"]), p["rule_summary"], p["source_ref"], clock.now_ms(),
                  clock.now_ms() + int(p["review_after_days"]) * 86_400_000, authority.ref))


def check(conn: sqlite3.Connection, clock: Clock, payload: dict) -> None:
    """Dışa iletişim aracının çağrısı için: izin kanıtı + ülke/kanal politikası. Eksikse OutreachDenied."""
    contact, channel, purpose, country = payload.get("target"), payload.get("channel"), payload.get("purpose"), payload.get("country")
    if not channel or not purpose or not country:
        raise OutreachDenied("dış iletişimde kanal, amaç ve ülke zorunlu (doğrulanamayan hedef)")
    now = clock.now_ms()
    pol = conn.execute("SELECT * FROM compliance_policies WHERE country=? AND channel=?", (country, channel)).fetchone()
    if pol is None:
        raise OutreachDenied(f"ülke/kanal politikası doğrulanmamış: {country}/{channel}")
    if pol["review_at_ms"] <= now:
        raise OutreachDenied(f"ülke/kanal politikasının yeniden doğrulama tarihi geçmiş: {country}/{channel}")
    if not pol["allowed"]:
        raise OutreachDenied(f"politika bu kanalı yasaklıyor: {country}/{channel}")
    recipients = payload.get("recipients")
    if recipients is not None and contact not in recipients:
        raise OutreachDenied("hedef alıcı listesinde değil (denetlenen ile gönderilen aynı olmalı)")
    extra = [k for k in ("cc", "bcc", "to", "reply_to") if k in payload]
    if extra:
        raise OutreachDenied(f"denetlenmeyen alıcı alanı: {extra}")
    for raw in sorted({contact, *(recipients or [])}):        # hedef VE listedeki herkes
        t = norm(raw)
        if conn.execute("SELECT 1 FROM contact_permissions WHERE contact_ref=? AND channel=? AND purpose=? AND withdrawn_ms IS NULL",
                        (t, channel, purpose)).fetchone():
            continue
        if conn.execute("SELECT 1 FROM contact_permissions WHERE contact_ref=? AND withdrawn_ms IS NOT NULL", (t,)).fetchone():
            raise OutreachDenied(f"iletişim izni geri çekilmiş: {raw}")
        raise OutreachDenied(f"iletişim izni kanıtı yok: {raw} ({channel}/{purpose})")
