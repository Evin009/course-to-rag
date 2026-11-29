"""Name + shared-password test login (APP_PASSWORD) and per-user projects."""
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from aicc_demo.web.app import create_app
from tests.test_web import CANVAS_URL, FOUND, InlineExecutor, fake_export

PASSWORD = "correct-horse-battery-staple"


def make_app(tmp_path, password=PASSWORD):
    return create_app(tmp_path / "projects.json", pdf_root=str(tmp_path / "pdf"),
                      executor=InlineExecutor(), app_password=password)


def client_for(app, name=None):
    client = TestClient(app, base_url="https://testserver")
    if name is not None:
        r = client.post("/api/login", json={"name": name, "password": PASSWORD})
        assert r.status_code == 204, r.text
    return client


def new_project(client, name="COT5407 Algorithms", url=CANVAS_URL):
    with patch("aicc_demo.canvas.find_linked_courses", return_value=FOUND):
        r = client.post("/api/projects", json={"name": name, "url": url})
    assert r.status_code == 201, r.text
    return r.json()


def test_api_needs_login_when_a_password_is_set(tmp_path):
    client = client_for(make_app(tmp_path))

    for path in ("/api/projects", "/api/config", "/api/docs", "/api/projects/x/pdfs.zip"):
        r = client.get(path)
        assert r.status_code == 401, path
        assert r.json()["detail"] == "login required"
    assert client.post("/api/projects", json={"name": "A", "url": "https://x"}).status_code == 401


def test_wrong_password_is_refused_and_right_one_opens_the_api(tmp_path):
    client = client_for(make_app(tmp_path))

    bad = client.post("/api/login", json={"name": "evin", "password": "nope"})
    assert bad.status_code == 401 and "aicc_session" not in bad.cookies

    good = client.post("/api/login", json={"name": "Evin", "password": PASSWORD})
    assert good.status_code == 204
    cookie = good.headers["set-cookie"].lower()
    assert "httponly" in cookie and "secure" in cookie and "samesite=lax" in cookie
    assert PASSWORD not in good.headers["set-cookie"]
    assert client.get("/api/projects").status_code == 200
    assert client.get("/api/config").json()["user"] == "evin"


@pytest.mark.parametrize("name", ["", "   ", "x" * 41, "evin<script>", "ev/in"])
def test_bad_names_are_refused(tmp_path, name):
    client = client_for(make_app(tmp_path))
    r = client.post("/api/login", json={"name": name, "password": PASSWORD})
    assert r.status_code == 422
    assert "aicc_session" not in r.cookies


def test_names_ignore_case_and_extra_spaces(tmp_path):
    app = make_app(tmp_path)
    project = new_project(client_for(app, "Dr  Smith "))
    assert [p["id"] for p in client_for(app, "dr smith").get("/api/projects").json()] == [project["id"]]


def test_forged_or_swapped_session_cookie_is_refused(tmp_path):
    app = make_app(tmp_path)
    client = client_for(app)
    client.cookies.set("aicc_session", "forged")
    assert client.get("/api/projects").status_code == 401

    evin = client_for(app, "evin").cookies.get("aicc_session")
    mentor = client_for(app, "mentor").cookies.get("aicc_session")
    swapped = mentor.split(".")[0] + "." + evin.split(".")[1]   # mentor's name, Evin's signature
    client.cookies.set("aicc_session", swapped)
    assert client.get("/api/projects").status_code == 401

    changed = client_for(make_app(tmp_path, password="a-new-password-now"))
    changed.cookies.set("aicc_session", evin)
    assert changed.get("/api/projects").status_code == 401   # changing the password logs everyone out


def test_logout_ends_the_session(tmp_path):
    client = client_for(make_app(tmp_path), "evin")
    assert client.post("/api/logout").status_code == 204
    assert client.get("/api/projects").status_code == 401


def test_each_user_sees_only_their_own_projects(tmp_path):
    app = make_app(tmp_path)
    evin, mentor = client_for(app, "evin"), client_for(app, "mentor")
    project = new_project(evin)
    link = project["links"][0]
    pid = project["id"]

    assert mentor.get("/api/projects").json() == []
    for method, path, body in [
        ("get", f"/api/projects/{pid}", None),
        ("post", f"/api/projects/{pid}/scan", None),
        ("post", f"/api/projects/{pid}/extract", {"link_ids": [link["id"]]}),
        ("post", f"/api/projects/{pid}/links/{link['id']}/skip-youtube", None),
        ("get", f"/api/projects/{pid}/links/{link['id']}/pdf", None),
        ("get", f"/api/projects/{pid}/pdfs.zip", None),
        ("delete", f"/api/projects/{pid}", None),
    ]:
        r = getattr(mentor, method)(path, **({"json": body} if body is not None else {}))
        assert r.status_code == 404, (method, path, r.status_code)
        assert "COT5407" not in r.text
    assert evin.get(f"/api/projects/{pid}").status_code == 200   # still there


def test_two_users_may_have_the_same_course_and_project_name(tmp_path):
    app = make_app(tmp_path)
    evin, mentor = client_for(app, "evin"), client_for(app, "mentor")
    new_project(evin)
    new_project(mentor)   # same name, same course: separate workspaces
    with patch("aicc_demo.canvas.find_linked_courses", return_value=FOUND):
        again = evin.post("/api/projects", json={"name": "Other", "url": CANVAS_URL})
    assert again.status_code == 409   # still one project per course per user


def test_pdfs_are_filed_under_the_owner(tmp_path):
    app = make_app(tmp_path)
    mentor = client_for(app, "Dr Smith")
    project = new_project(mentor)
    first = project["links"][0]
    assert project["folder"] == "dr-smith/cot5407-algorithms"

    with patch("aicc_demo.export.export_course", side_effect=fake_export):
        mentor.post(f"/api/projects/{project['id']}/extract", json={"link_ids": [first["id"]], "text_only": True})

    assert (tmp_path / "pdf" / "dr-smith" / "cot5407-algorithms" / "01-cot5407-asymptotic.pdf").exists()


def test_page_itself_loads_without_login_so_it_can_ask(tmp_path):
    client = client_for(make_app(tmp_path))
    assert client.get("/").status_code == 200


def test_no_password_means_no_gate_and_one_shared_workspace(tmp_path):
    client = client_for(make_app(tmp_path, password=None))
    assert client.get("/api/projects").status_code == 200
    assert client.get("/api/config").json()["user"] is None
    assert client.post("/api/login", json={"name": "a", "password": "x"}).status_code in (404, 405)
    project = new_project(client)
    assert project["folder"] == "cot5407-algorithms"
