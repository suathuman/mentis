"""Tekrar tespiti (ADR-115): aynı kuralı söyleyen ilkeler tek kayıt sayılır; tekrar bağımsız kanıt değildir; zıt öğüt tekrar sayılmaz."""
import json

from domains.core import dedupe, principles


def add(env, pid, rule, task, ms):
    env.conn.execute("INSERT INTO principles (principle_id, track, rule, basis, limit_text, urls_json, strength, source_task_id, norm, created_ms) VALUES (?,?,?,?,?,?,?,?,?,?)",
                     (pid, "para", rule, "dayanak", "sınır", json.dumps(["https://a.example"]), "KAYNAKLI", task, pid, ms))


def test_duplicates_are_found_judged_and_removed_from_what_tasks_receive(env):
    add(env, "ILK-PAR-000001", "Soğuk e-posta göndermeden önce gönderen hesapları iki hafta ısındır", "TASK-CALISMA-AAAAAA-0-001", 1)
    add(env, "ILK-PAR-000002", "Kuantum bilgisayarların hata düzeltme kodlarını karşılaştır", "TASK-OGRENME-ARA-01", 2)
    add(env, "ILK-PAR-000003", "Gönderen hesapları soğuk e-posta öncesinde iki hafta boyunca ısındır", "TASK-CALISMA-AAAAAA-0-007", 3)
    add(env, "ILK-PAR-000004", "Soğuk e-posta hesaplarını gönderimden önce iki hafta ısındır", "TASK-CALISMA-BBBBBB-0-002", 4)
    env.conn.commit()
    pend = dedupe.pending(env.conn, env.clock)
    assert [p["principle_id"] for p in pend] == ["ILK-PAR-000003", "ILK-PAR-000004"]             # ilk iki ilkenin eski ve benzer adayı yok: model çağrılmadan işaretlenir
    assert env.conn.execute("SELECT COUNT(*) FROM principle_links WHERE same_as IS NULL").fetchone()[0] == 2
    p3, p4 = pend
    assert p3["candidates"][0] == "ILK-PAR-000001" and "yeni_kural" in p3["text"] and dedupe.plan("X", p3["candidates"])[1]["provider_id"] == "typesafe_jev"

    def ans(choice, prob):
        return json.dumps({"ayni": {"type": "choice", "choice": choice, "probabilities": {choice: prob}}})
    assert dedupe.store(env.conn, env.clock, p3["task_id"], ans("A", 0.93), p3["candidates"]) is True
    assert dedupe.store(env.conn, env.clock, p4["task_id"], ans("A", 0.6), p4["candidates"]) is True       # eşiğin altı: tekrar sayılmaz
    assert dedupe.store(env.conn, env.clock, p4["task_id"], "bozuk", p4["candidates"]) is False and dedupe.store(env.conn, env.clock, p4["task_id"], ans("Z", 0.9), p4["candidates"]) is False
    assert dedupe.duplicates(env.conn) == {"ILK-PAR-000001": ["ILK-PAR-000003"]}
    ids = [p["id"] for p in principles.select(env.conn, limit=10)]
    assert "ILK-PAR-000003" not in ids and {"ILK-PAR-000001", "ILK-PAR-000004"} <= set(ids)       # tekrar işe verilmez; asıl kayıt ve eşiği geçmeyen kalır
    line = next(ln for ln in principles.evidence_lines(env.conn, limit=10) if "ILK-PAR-000001" in ln)
    assert "aynı kural 1 kayıtta daha geçiyor; 1 ayrı kaynak grubu" in line and "bağımsız doğrulama değildir" in line      # aynı kanalın iki videosu tek kaynak grubudur
    dedupe.store(env.conn, env.clock, p4["task_id"], ans("A", 0.9), p4["candidates"])
    assert dedupe.support(env.conn)["ILK-PAR-000001"] == {"repeats": 2, "groups": 2}             # başka kanalda da geçiyor: iki kaynak grubu
    assert dedupe.pending(env.conn, env.clock) == [] and "2 tanesi başka bir ilkenin tekrarı" in dedupe.summary_line(env.conn)
