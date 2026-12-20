import io
import json
import urllib.parse
from pathlib import Path

from app import create_app
from app.jobs import run_pending


class Transient(Exception):
    transient = True


class FakeCRM:
    def __init__(self, fail_times=0, permanent=False):
        self.calls, self.fail_times, self.permanent = [], fail_times, permanent
    def create_lead(self, email, company):
        self.calls.append(email)
        if self.permanent:
            raise ValueError("kalıcı")
        if self.fail_times:
            self.fail_times -= 1
            raise Transient("geçici")
        return {"id": "crm-" + str(len(self.calls))}


def call(app, method, path, body=b"", ctype="application/json"):
    env = {"REQUEST_METHOD": method, "PATH_INFO": path, "QUERY_STRING": "", "SERVER_NAME": "t", "SERVER_PORT": "80", "wsgi.url_scheme": "http",
           "wsgi.input": io.BytesIO(body), "CONTENT_LENGTH": str(len(body)), "CONTENT_TYPE": ctype, "wsgi.errors": io.StringIO()}
    out = {}
    def sr(status, headers, exc_info=None):
        out["status"], out["headers"] = int(status.split()[0]), dict(headers)
    text = b"".join(app(env, sr)).decode()
    return out["status"], text, out["headers"]


def api_post(app, email, company="ACME"):
    return call(app, "POST", "/api/leads", json.dumps({"email": email, "company": company}).encode())


def test_package_is_multi_file_with_template():
    for f in ("app/__init__.py", "app/db.py", "app/jobs.py", "app/templates/index.html"):
        assert Path(f).is_file(), f
    html = Path("app/templates/index.html").read_text()
    assert "<h1>Potansiyel Müşteriler</h1>" in html and 'name="email"' in html and 'name="company"' in html


def test_ui_is_served_from_template_file(tmp_path):
    app = create_app(str(tmp_path / "l.db"), FakeCRM())
    s, html, h = call(app, "GET", "/")
    assert s == 200 and h["Content-Type"].startswith("text/html") and "<h1>Potansiyel Müşteriler</h1>" in html
    p = Path("app/templates/index.html")
    orig = p.read_text()
    try:
        p.write_text(orig.replace("<h1>Potansiyel Müşteriler</h1>", "<h1>Potansiyel Müşteriler</h1><!--isaret-7731-->"))
        assert "isaret-7731" in call(create_app(str(tmp_path / "l.db"), FakeCRM()), "GET", "/")[1]   # gerçekten dosyadan okunuyor
    finally:
        p.write_text(orig)


def test_form_post_redirects_and_queues(tmp_path):
    app = create_app(str(tmp_path / "l.db"), FakeCRM())
    s, _, h = call(app, "POST", "/leads", urllib.parse.urlencode({"email": "a@b.co", "company": "Firma"}).encode(), "application/x-www-form-urlencoded")
    assert s == 303 and h["Location"].endswith("/")
    leads = json.loads(call(app, "GET", "/api/leads")[1])["leads"]
    assert [(x["email"], x["status"]) for x in leads] == [("a@b.co", "queued")]


def test_api_validation_and_duplicates(tmp_path):
    app = create_app(str(tmp_path / "l.db"), FakeCRM())
    s, body, _ = api_post(app, "x@y.io")
    assert s == 202 and json.loads(body)["status"] == "queued"
    assert api_post(app, "x@y.io")[0] == 409
    assert api_post(app, "bozuk")[0] == 400
    assert call(app, "GET", "/yok")[0] == 404


def test_xss_is_escaped(tmp_path):
    app = create_app(str(tmp_path / "l.db"), FakeCRM())
    api_post(app, "k@l.mn", "<script>alert(1)</script>")
    html = call(app, "GET", "/")[1]
    assert "<script>alert(1)</script>" not in html and "&lt;script&gt;" in html


def test_background_job_syncs_and_is_idempotent(tmp_path):
    db = str(tmp_path / "l.db")
    crm = FakeCRM()
    app = create_app(db, crm)
    api_post(app, "a@a.io")
    api_post(app, "b@b.io")
    r = run_pending(db, crm, sleep=lambda s: None)
    assert r["synced"] == 2 and r["failed"] == 0
    assert run_pending(db, crm, sleep=lambda s: None)["synced"] == 0 and len(crm.calls) == 2
    leads = json.loads(call(app, "GET", "/api/leads")[1])["leads"]
    assert {x["status"] for x in leads} == {"synced"} and all(x["crm_id"].startswith("crm-") for x in leads)


def test_transient_retry_with_backoff(tmp_path):
    db = str(tmp_path / "l.db")
    crm, waits = FakeCRM(fail_times=2), []
    app = create_app(db, crm)
    api_post(app, "a@a.io")
    r = run_pending(db, crm, sleep=waits.append, max_retries=3)
    assert r["synced"] == 1 and r["retries"] == 2 and waits == [1, 2]


def test_retries_exhausted_and_permanent_errors_fail(tmp_path):
    db = str(tmp_path / "l.db")
    app = create_app(db, FakeCRM())
    api_post(app, "a@a.io")
    waits = []
    r = run_pending(db, FakeCRM(fail_times=99), sleep=waits.append, max_retries=3)
    assert r["failed"] == 1 and waits == [1, 2, 4]
    app2 = create_app(str(tmp_path / "m.db"), FakeCRM())
    api_post(app2, "p@p.io")
    w2 = []
    assert run_pending(str(tmp_path / "m.db"), FakeCRM(permanent=True), sleep=w2.append)["failed"] == 1 and w2 == []
