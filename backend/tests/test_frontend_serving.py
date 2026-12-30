from app import create_app
from dbtarget import new_target


def make(tmp_path, with_build=True):
    dist = tmp_path / "dist"
    if with_build:
        (dist / "assets").mkdir(parents=True)
        (dist / "index.html").write_text("<!doctype html><title>BugSense</title>")
        (dist / "assets" / "app-123.js").write_text("console.log(1)")
    (tmp_path / "secret.txt").write_text("outside the build folder")
    return create_app({"TESTING": True, "DATABASE": new_target(tmp_path), "FRONTEND_DIST": str(dist)}).test_client()


def test_home_and_react_routes_return_the_app(tmp_path):
    c = make(tmp_path)
    for url in ("/", "/history", "/scans/3", "/admin", "/login"):
        r = c.get(url)
        assert r.status_code == 200 and b"<title>BugSense</title>" in r.data
        assert "no-cache" in r.headers["Cache-Control"]


def test_built_files_are_served_and_cached(tmp_path):
    r = make(tmp_path).get("/assets/app-123.js")
    assert r.status_code == 200 and b"console.log" in r.data
    assert "immutable" in r.headers["Cache-Control"]


def test_unknown_api_address_is_json_404_not_the_app(tmp_path):
    r = make(tmp_path).get("/api/nothing-here")
    assert r.status_code == 404 and r.get_json()["error"]


def test_api_still_works_with_the_frontend_on(tmp_path):
    assert make(tmp_path).get("/api/health").get_json() == {"status": "ok"}


def test_cannot_read_files_outside_the_build_folder(tmp_path):
    c = make(tmp_path)
    for url in ("/../secret.txt", "/..%2fsecret.txt", "/assets/../../secret.txt", "/%2e%2e/secret.txt"):
        assert b"outside the build folder" not in c.get(url).data


def test_without_a_build_the_site_root_is_a_plain_404(tmp_path):
    r = make(tmp_path, with_build=False).get("/")
    assert r.status_code == 404


def test_security_headers_present(tmp_path):
    r = make(tmp_path).get("/api/health")
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"