"""Fikir yaşam döngüsü ve panel girişi (ADR-108): fikir talimat değildir; 'sakla' iş başlatmaz; onayı yalnız kullanıcı verir; panel yazması korumalıdır."""
import json
from types import SimpleNamespace

import pytest

from apps.ilerleme import server
from domains.core import ideas
from domains.ventures import research


def test_classification_never_guesses_execute_and_keeps_notes_as_notes():
    assert ideas.classify("Bu fikir şimdilik sadece aklımda, sakla: evcil hayvan sigortası karşılaştırma sitesi") [1] == "sakla"
    assert ideas.classify("Şu sektördeki iş modelini araştır, gerçekten kârlı mı değerlendir") == ("arastirma_konusu", "arastir")
    assert ideas.classify("https://www.youtube.com/watch?v=abc bu videoya bak")[0] == "kaynak"
    assert all(ideas.classify(t)[1] != "uygula" for t in ("hemen yap bunu lütfen şimdi", "müşterilere e-posta gönder", "iş fikri: abonelik kutusu"))


def test_capture_records_lifecycle_and_only_research_intent_adds_a_question(env):
    a = ideas.capture(env.conn, env.clock, env.keys, env.home, "Bu fikir şimdilik sadece aklımda, sakla: küçük oteller için yorum yanıtlama hizmeti")
    assert (a["intent"], a["stage"]) == ("sakla", "YAKALANDI")
    n = len(research.all_items(env.conn))
    b = ideas.capture(env.conn, env.clock, env.keys, env.home, "Küçük otellerin çevrim içi yorumlara yanıt vermek için bugün ne kullandığını ve ne ödediğini araştır")
    assert (b["intent"], b["stage"]) == ("arastir", "ARASTIRILIYOR") and len(research.all_items(env.conn)) == n + 1
    c = ideas.capture(env.conn, env.clock, env.keys, env.home, "Ali Veli'nin ali.veli@example.com adresine yazıp bu konuyu araştır lütfen", intent="arastir")
    assert c["stage"] == "ANLASILDI" and len(research.all_items(env.conn)) == n + 1               # kişisel bilgi içeren soru web'e gitmez
    assert env.conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0 and env.conn.execute("SELECT COUNT(*) FROM permissions").fetchone()[0] == 0     # hiçbir niyet iş ya da yetki doğurmaz
    with pytest.raises(ideas.IdeaError):
        ideas.set_stage(env.conn, env.clock, a["record_id"], "ONAYLANDI", actor="agent:sample_agent")      # sistem kendi kendine onaylayamaz
    ideas.set_stage(env.conn, env.clock, a["record_id"], "ONAYLANDI", actor="user:panel", note="deneyelim")
    board = {x["record_id"]: x for x in ideas.board(env.conn, env.keys)}
    assert board[a["record_id"]]["stage"] == "ONAYLANDI" and [e["stage"] for e in board[a["record_id"]]["events"]] == ["YAKALANDI", "ONAYLANDI"]
    lines = ideas.evidence_lines(env.conn, env.keys)
    assert any("niyet: arastir" in ln for ln in lines) and sum("YALNIZ KAYIT" in ln for ln in lines) == 0     # onaylanan 'sakla' fikri de hâlâ niyetini taşır
    assert any("niyet: sakla" in ln for ln in lines)


def test_panel_request_is_validated_and_text_goes_through_stdin_not_argv():
    seen = {}

    def run(args, **kw):
        seen.update(args=args, input=kw.get("input"))
        return SimpleNamespace(returncode=0, stdout="Kaydedildi", stderr="")
    r = server.handle_idea({"text": "Yeni bir iş fikri: yerel fırınlar için sipariş sayfası", "intent": "degerlendir", "kind": "is_fikri"}, run=run)
    assert r["ok"] and seen["input"].startswith("Yeni bir iş fikri") and "--stdin" in seen["args"] and not any("fırın" in a for a in seen["args"])
    assert seen["args"][-4:] == ["--niyet", "degerlendir", "--tur", "is_fikri"] and "user:panel" in seen["args"]
    assert server.handle_idea({"text": "kısa"}, run=run)["ok"] is False
    seen.clear()
    assert server.handle_idea({"text": "Geçerli uzunlukta bir fikir metni burada", "intent": "sil-hepsini", "kind": "; rm -rf"}, run=run)["ok"] and "--niyet" not in seen["args"] and "--tur" not in seen["args"]
    assert server.handle_idea({"action": "stage", "record_id": "MEM-ABC123", "stage": "tamamlandi"}, run=run)["ok"] is False       # panelden yalnız onayla / duraklat / reddet
    assert server.handle_idea({"action": "stage", "record_id": "x; rm", "stage": "onaylandi"}, run=run)["ok"] is False
    assert server.handle_idea({"action": "stage", "record_id": "MEM-ABC123", "stage": "onaylandi"}, run=run)["ok"] and seen["args"][2:5] == ["--asama", "MEM-ABC123", "onaylandi"]


def test_post_requires_same_origin_json_and_session_token():
    """Başka bir web sayfası yerel adrese istek gönderip fikir ekleyemez."""
    import io
    out = {}

    class Fake(server.H):
        def __init__(self, headers, body):
            self.headers, self.rfile, self.path, self.server = headers, io.BytesIO(body), "/api/fikir", SimpleNamespace(server_address=("127.0.0.1", 8765))

        def _send(self, code, body, ctype):
            out["code"] = code
    good = {"Host": "127.0.0.1:8765", "Origin": "http://127.0.0.1:8765", "Content-Type": "application/json"}
    body = json.dumps({"text": "kısa", "token": server.TOKEN}).encode()
    for bad in ({**good, "Origin": "https://kotu.example"}, {**good, "Content-Type": "text/plain"}, {**good, "Host": "kotu.example"}, {k: v for k, v in good.items() if k != "Origin"}):
        Fake({**bad, "Content-Length": str(len(body))}, body).do_POST()
        assert out["code"] == 403
    wrong = json.dumps({"text": "x" * 20, "token": "yanlış"}).encode()
    Fake({**good, "Content-Length": str(len(wrong))}, wrong).do_POST()
    assert out["code"] == 403
    Fake({**good, "Content-Length": str(len(body))}, body).do_POST()
    assert out["code"] == 400                                                                    # belirteç doğru; içerik kuralı (10 karakter) reddetti
