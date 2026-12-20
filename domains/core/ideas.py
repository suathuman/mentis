"""Kullanıcının fikirleri (docs/13 CORE, docs/08 Memory): kullanıcının kendi sözü, kaynaklı ve tarihli olarak hafızaya yazılır.

Fikir bir TALİMAT değildir: sistemi hiçbir işe yetkilendirmez, kalıcı emir olmaz (§13.2). Strateji ve hızlı komut, fikirleri
"kullanıcının kendi sözü" etiketiyle kanıt olarak görür; bir fikri işe çevirmek ayrı bir görev ve ayrı bir izindir.
Sınıf CONFIDENTIAL: yalnızca adı sözleşmede yazılı sağlayıcıya (kullanıcının kendi hesabı) gidebilir (ADR-063).
"""
from __future__ import annotations

import time

from kernel import content
from kernel.ids import new_id
from kernel.memory import Memory

MIN_LEN, MAX_LEN, PREFIX = 10, 4000, "fikir:"


class IdeaError(Exception):
    pass


def add(conn, clock, keys, home, text: str, *, actor: str = "user:cli") -> dict:
    text = text.strip()
    if not MIN_LEN <= len(text) <= MAX_LEN:
        raise IdeaError(f"Fikir {MIN_LEN}–{MAX_LEN} karakter olmalı.")
    key = f"{PREFIX}{time.strftime('%Y%m%d-%H%M%S', time.localtime(clock.now_ms() / 1000))}-{new_id('F')[2:8].lower()}"
    src = content.put(conn, clock, keys, text, data_class="CONFIDENTIAL", domain="CORE", project_id=None, origin="USER", trusted=True, source_ref=f"user:{key}")
    rec = Memory(conn, clock, keys, home).remember(domain="CORE", project_id=None, data_class="CONFIDENTIAL", claim_type="OBSERVATION", kind="NOTE",
                                                   subject_key=key, text=text, source_item_id=src, actor=actor)
    conn.commit()
    return {"record_id": rec["record_id"], "subject_key": key}


# ---------------------------------------------------------------- yaşam döngüsü (ADR-108)
STAGES = ("YAKALANDI", "ANLASILDI", "ARASTIRILIYOR", "DEGERLENDIRILDI", "ONERILDI", "ONAYLANDI", "PLANLANDI", "YURUTULUYOR", "DOGRULANIYOR", "TAMAMLANDI", "DURAKLATILDI", "REDDEDILDI")
USER_ONLY = ("ONAYLANDI", "DURAKLATILDI", "REDDEDILDI")      # bu geçişleri yalnız kullanıcı yapar; sistem bir fikri kendisi onaylayamaz
KINDS = ("is_fikri", "proje", "kisisel_hedef", "arastirma_konusu", "ozellik_istegi", "kaynak", "dusunce")
INTENTS = ("sakla", "arastir", "degerlendir", "uygula")
STAGE_TR = {"YAKALANDI": "yakalandı", "ANLASILDI": "anlaşıldı", "ARASTIRILIYOR": "araştırılıyor", "DEGERLENDIRILDI": "değerlendirildi", "ONERILDI": "önerildi", "ONAYLANDI": "onaylandı",
            "PLANLANDI": "planlandı", "YURUTULUYOR": "yürütülüyor", "DOGRULANIYOR": "doğrulanıyor", "TAMAMLANDI": "tamamlandı", "DURAKLATILDI": "duraklatıldı", "REDDEDILDI": "reddedildi"}


def classify(text: str) -> tuple[str, str]:
    """Tür ve niyetin ilk tahmini (kodla, anahtar sözcükle). Kullanıcı açıkça belirttiyse o geçerlidir; emin olunamayan durumda varsayılan
    'düşünce' ve 'değerlendir'dir — 'uygula' asla tahmin edilmez."""
    import re
    low = text.lower()
    kind = ("kaynak" if re.search(r"https?://", low) else "arastirma_konusu" if re.search(r"\baraştır|\bincele|\böğren", low) else "is_fikri" if re.search(r"iş fikri|iş modeli|sat(mak|ıl|ış)|müşteri|para kazan|girişim", low)
            else "ozellik_istegi" if re.search(r"özellik|ekle(n|y)|geliştir|panel|arayüz", low) else "kisisel_hedef" if re.search(r"hedefim|istiyorum ki ben|kendim için", low) else "proje" if "proje" in low else "dusunce")
    intent = "sakla" if re.search(r"şimdilik|sadece aklımda|sakla|ileride|sonra bak", low) else "arastir" if re.search(r"\baraştır|\bincele|\böğren", low) else "degerlendir"
    return kind, intent


def capture(conn, clock, keys, home, text: str, *, kind: str | None = None, intent: str | None = None, actor: str = "user:cli") -> dict:
    """Fikri kaydeder ve yaşam döngüsünü başlatır. 'sakla' niyeti hiçbir iş başlatmaz. 'arastir' niyeti fikri öğrenme sorusu olarak müfredata ekler
    (kişisel bilgi içeriyorsa eklenmez ve bu, kayda yazılır). Hiçbir niyet yetki doğurmaz."""
    k0, i0 = classify(text)
    kind, intent = kind or k0, intent or i0
    if kind not in KINDS or intent not in INTENTS:
        raise IdeaError("Tür ya da niyet tanınmıyor.")
    r = add(conn, clock, keys, home, text, actor=actor)
    now, stage, note = clock.now_ms(), "YAKALANDI", f"tür: {kind}; niyet: {intent}"
    conn.execute("INSERT INTO idea_states (record_id, kind, intent, stage, updated_ms) VALUES (?,?,?,?,?)", (r["record_id"], kind, intent, stage, now))
    conn.execute("INSERT INTO idea_events (record_id, stage, actor, note, at_ms) VALUES (?,?,?,?,?)", (r["record_id"], stage, actor, note, now))
    if intent == "arastir":
        from domains.ventures import research
        q = " ".join(text.split())[:600]
        added, bad = research.add_items(conn, clock, [{"track": "para" if kind in ("is_fikri", "kaynak") else "arastirma", "question": q, "why": "Kullanıcının panelden eklediği araştırma isteği"}], origin="USER", actor=actor)
        set_stage(conn, clock, r["record_id"], "ARASTIRILIYOR" if added else "ANLASILDI", actor="system:ideas",
                  note="öğrenme sorusu olarak müfredata eklendi; sıradaki koşuda öncelikle araştırılacak" if added else f"araştırma sorusu olarak eklenemedi ({', '.join(bad) or 'bilinmiyor'}); yalnız kayıt olarak duruyor")
    conn.commit()
    return {**r, "kind": kind, "intent": intent, "stage": state(conn, r["record_id"])["stage"]}


def state(conn, record_id: str) -> dict | None:
    try:
        r = conn.execute("SELECT * FROM idea_states WHERE record_id=?", (record_id,)).fetchone()
    except Exception:  # noqa: BLE001 — eski şema
        return None
    return dict(r) if r else None


def set_stage(conn, clock, record_id: str, stage: str, *, actor: str, note: str = "") -> None:
    if stage not in STAGES:
        raise IdeaError(f"Bilinmeyen aşama: {stage}")
    if stage in USER_ONLY and not actor.startswith("user"):
        raise IdeaError("Bu geçişi yalnız kullanıcı yapabilir.")
    cur = state(conn, record_id)
    if cur is None:                                            # yaşam döngüsü öncesinde kaydedilmiş fikir: ilk aşama kaydı açılır
        conn.execute("INSERT INTO idea_states (record_id, kind, intent, stage, updated_ms) VALUES (?,?,?,?,?)", (record_id, "dusunce", "sakla", stage, clock.now_ms()))
    else:
        conn.execute("UPDATE idea_states SET stage=?, updated_ms=? WHERE record_id=?", (stage, clock.now_ms(), record_id))
    conn.execute("INSERT INTO idea_events (record_id, stage, actor, note, at_ms) VALUES (?,?,?,?,?)", (record_id, stage, actor, note[:500], clock.now_ms()))


def board(conn, keys) -> list[dict]:
    """Panel için: her fikir, türü, niyeti, aşaması ve geçmişiyle (yeniden eskiye)."""
    out = []
    for it in reversed(listing(conn, keys)):
        st = state(conn, it["record_id"]) or {"kind": "dusunce", "intent": "sakla", "stage": "YAKALANDI"}
        try:
            ev = [dict(e) for e in conn.execute("SELECT stage, actor, note, at_ms FROM idea_events WHERE record_id=? ORDER BY at_ms", (it["record_id"],)).fetchall()]
        except Exception:  # noqa: BLE001
            ev = []
        out.append({"record_id": it["record_id"], "at_ms": it["recorded_ms"], "text": it["text"], "kind": st["kind"], "intent": st["intent"], "stage": st["stage"], "events": ev})
    return out


def listing(conn, keys) -> list[dict]:
    """Geçerli (silinmemiş, yerine yenisi yazılmamış) fikirler, eskiden yeniye."""
    rows = conn.execute("SELECT record_id, subject_key, text_item_id, recorded_ms FROM memory_records WHERE domain='CORE' AND kind='NOTE' AND created_by LIKE 'user%' AND subject_key LIKE ? "
                        "AND superseded_by IS NULL ORDER BY recorded_ms, rowid", (PREFIX + "%",)).fetchall()
    return [{"record_id": r["record_id"], "subject_key": r["subject_key"], "recorded_ms": r["recorded_ms"],
             "text": content.read_internal(conn, keys, r["text_item_id"])} for r in rows]


def evidence_lines(conn, keys, limit: int = 30, width: int = 500) -> list[str]:
    """Strateji kanıt demeti için satırlar: en yeni `limit` fikir. Etiket, bunun kullanıcının sözü olduğunu ama doğrulanmış olgu olmadığını söyler."""
    out = []
    for it in listing(conn, keys)[-limit:]:
        day = time.strftime("%Y-%m-%d", time.localtime(it["recorded_ms"] / 1000))
        st = state(conn, it["record_id"])
        tag = f"; niyet: {st['intent']}, aşama: {STAGE_TR[st['stage']]}" + (" — YALNIZ KAYIT: bunun için iş başlatma" if st["intent"] == "sakla" and st["stage"] in ("YAKALANDI", "ANLASILDI", "DURAKLATILDI", "REDDEDILDI") else "") if st else ""
        out.append(f"kullanıcı fikri ({day}; kendi sözü, doğrulanmış olgu ya da talimat değil{tag}): {' '.join(it['text'].split())[:width]}")
    return out
