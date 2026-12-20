"""Düşen işin yeniden denenmesi için ortak kural: aynı iş en çok `attempts` kez açılır; kimlikler `<taban>`, `<taban>-R1`, `<taban>-R2`."""
import sqlite3

FAILED = ("FAILED", "CANCELLED")


def ids(base: str, attempts: int = 3) -> list[str]:
    return [base] + [f"{base}-R{i}" for i in range(1, attempts)]


def _quota_fails(conn: sqlite3.Connection, base: str) -> int:
    """Hesap limiti yüzünden düşen denemeler: işin kusuru değildir, deneme hakkından sayılmaz (ADR-103)."""
    try:
        quota = conn.execute("SELECT COUNT(DISTINCT task_id) FROM model_calls WHERE (task_id=? OR task_id LIKE ?) AND (last_reason LIKE '%limit%' OR last_reason LIKE '%Limit%')",
                             (base, base + "-R%")).fetchone()[0]
        unrun = conn.execute("SELECT COUNT(*) FROM tasks t WHERE (t.task_id=? OR t.task_id LIKE ?) AND t.state='CANCELLED' AND NOT EXISTS (SELECT 1 FROM model_calls m WHERE m.task_id=t.task_id)",
                             (base, base + "-R%")).fetchone()[0]           # hiç çalışmadan iptal edilen (ör. başka sağlayıcıya yönlendirilen) deneme de sayılmaz
        return quota + unrun
    except sqlite3.OperationalError:
        return 0


def next_tid(conn: sqlite3.Connection, base: str, attempts: int = 3) -> str | None:
    """Açılacak görevin kimliği. Önceki deneme sürüyorsa ya da tamamlandıysa None; bütün denemeler düştüyse yine None.
    Hesap limiti yüzünden düşen denemeler sayılmaz (en çok 12 kimlik)."""
    attempts = min(12, attempts + _quota_fails(conn, base))
    for tid in ids(base, attempts):
        r = conn.execute("SELECT state FROM tasks WHERE task_id=?", (tid,)).fetchone()
        if r is None:
            return tid
        if r["state"] not in FAILED:
            return None
    return None


def done_tid(conn: sqlite3.Connection, base: str, attempts: int = 12) -> str | None:
    """Tamamlanmış denemenin kimliği (varsa)."""
    for tid in ids(base, attempts):
        r = conn.execute("SELECT state FROM tasks WHERE task_id=?", (tid,)).fetchone()
        if r and r["state"] == "COMPLETED":
            return tid
    return None


def exhausted(conn: sqlite3.Connection, base: str, attempts: int = 3) -> bool:
    return all((conn.execute("SELECT state FROM tasks WHERE task_id=?", (t,)).fetchone() or {"state": None})["state"] in FAILED for t in ids(base, attempts))
