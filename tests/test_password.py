"""Shared-password gate for the cloud app (APP_PASSWORD)."""
from fastapi.testclient import TestClient

from aicc_demo.web.app import create_app

PASSWORD = "correct-horse-battery-staple"


def make_client(tmp_path, password=PASSWORD):
    app = create_app(tmp_path / "projects.json", pdf_root=str(tmp_path / "pdf"), app_password=password)
    return TestClient(app, base_url="https://testserver")


def test_api_needs_login_when_a_password_is_set(tmp_path):
    client = make_client(tmp_path)

    for path in ("/api/projects", "/api/config", "/api/docs", "/api/projects/x/pdfs.zip"):
        r = client.get(path)
        assert r.status_code == 401, path
        assert r.json()["detail"] == "login required"
    assert client.post("/api/projects", json={"name": "A", "url": "https://x"}).status_code == 401


def test_wrong_password_is_refused_and_right_one_opens_the_api(tmp_path):
    client = make_client(tmp_path)

    bad = client.post("/api/login", json={"password": "nope"})
    assert bad.status_code == 401 and "aicc_session" not in bad.cookies

    good = client.post("/api/login", json={"password": PASSWORD})
    assert good.status_code == 204
    cookie = good.headers["set-cookie"].lower()
    assert "httponly" in cookie and "secure" in cookie and "samesite=lax" in cookie
    assert PASSWORD not in good.headers["set-cookie"]
    assert client.get("/api/projects").status_code == 200


def test_forged_or_old_session_cookie_is_refused(tmp_path):
    client = make_client(tmp_path)
    client.cookies.set("aicc_session", "forged")
    assert client.get("/api/projects").status_code == 401

    client.cookies.clear()
    client.post("/api/login", json={"password": PASSWORD})
    old = client.cookies.get("aicc_session")
    changed = make_client(tmp_path, password="a-new-password-now")
    changed.cookies.set("aicc_session", old)
    assert changed.get("/api/projects").status_code == 401   # changing the password logs everyone out


def test_page_itself_loads_without_login_so_it_can_ask(tmp_path):
    client = make_client(tmp_path)
    assert client.get("/").status_code == 200


def test_no_password_means_no_gate(tmp_path):
    client = make_client(tmp_path, password=None)
    assert client.get("/api/projects").status_code == 200
    assert client.post("/api/login", json={"password": "x"}).status_code in (404, 405)
