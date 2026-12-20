"""Zihin ekranı: MENTIS'in kendi kayıtlarından okunur, yalnız okur."""
import sqlite3

from apps.ilerleme import zihin


def test_mind_view_reads_own_records_without_writing(env, tmp_path):
    env.conn.execute("INSERT INTO focus_log (focus_id, phase, top_json, drop_text, reason, metric, prior_outcome, task_id, created_ms) VALUES (?,?,?,?,?,?,?,?,?)",
                     ("ODK-1", "sina", '["bir iş"]', "x", "neden", "ölçüt", "ilk odak", None, 1))
    env.conn.commit()
    db = env.home / "control.db"
    d = zihin.build(db)
    assert d["odak"][0]["en_degerli"] == ["bir iş"] and d["sayilar"]["ilke"] == 0 and isinstance(d["su_an"], list)
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    assert con.execute("SELECT COUNT(*) FROM focus_log").fetchone()[0] == 1
