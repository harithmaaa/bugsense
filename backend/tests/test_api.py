import io
from pathlib import Path

SAMPLES = Path(__file__).parent.parent / "samples"


def read_sample(name):
    return (SAMPLES / name).read_text(encoding="utf-8")


def scan(client, code, filename="test.py"):
    return client.post("/api/scan", json={"code": code, "filename": filename})


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_rules_lists_seven_rules(client):
    assert len(client.get("/api/rules").get_json()) == 7


def test_scan_buggy_sample_and_save_it(client):
    response = scan(client, read_sample("buggy_sample.py"), "buggy_sample.py")
    assert response.status_code == 201
    body = response.get_json()
    assert body["summary"]["total"] == 8
    assert body["summary"]["by_severity"] == {"High": 3, "Medium": 4, "Low": 1}

    history = client.get("/api/scans").get_json()
    assert len(history) == 1
    assert history[0]["total_findings"] == 8


def test_scan_detail_returns_code_and_findings(client):
    code = 'password = "abc"\n'
    scan_id = scan(client, code).get_json()["scan_id"]
    detail = client.get(f"/api/scans/{scan_id}").get_json()
    assert detail["source_code"] == code
    assert detail["findings"][0]["rule"] == "hardcoded-secret"


def test_clean_code_gives_zero_findings(client):
    response = scan(client, read_sample("clean_sample.py"))
    assert response.status_code == 201
    assert response.get_json()["summary"]["total"] == 0


def test_file_upload(client):
    data = {"file": (io.BytesIO(b"x = eval(y)\n"), "upload.py")}
    response = client.post("/api/scan", data=data, content_type="multipart/form-data")
    assert response.status_code == 201
    assert response.get_json()["findings"][0]["rule"] == "dangerous-call"


def test_upload_rejects_non_python_files(client):
    data = {"file": (io.BytesIO(b"hello"), "notes.txt")}
    response = client.post("/api/scan", data=data, content_type="multipart/form-data")
    assert response.status_code == 400


def test_empty_code_is_rejected(client):
    assert scan(client, "").status_code == 400
    assert scan(client, "   \n").status_code == 400


def test_syntax_error_gives_422_and_is_not_saved(client):
    response = scan(client, "def broken(:\n")
    assert response.status_code == 422
    assert response.get_json()["syntax_error"]["line"] == 1
    assert client.get("/api/scans").get_json() == []


def test_too_large_code_gives_413(client):
    response = scan(client, "x = 1\n" * 200_000)
    assert response.status_code == 413


def test_unknown_scan_gives_404(client):
    assert client.get("/api/scans/999").status_code == 404
    assert client.delete("/api/scans/999").status_code == 404


def test_delete_removes_the_scan(client):
    scan_id = scan(client, 'password = "abc"\n').get_json()["scan_id"]
    assert client.delete(f"/api/scans/{scan_id}").status_code == 204
    assert client.get(f"/api/scans/{scan_id}").status_code == 404


def test_stats_add_up(client):
    scan(client, read_sample("buggy_sample.py"))
    scan(client, 'password = "abc"\n')
    stats = client.get("/api/stats").get_json()
    assert stats["total_scans"] == 2
    assert stats["total_findings"] == 9