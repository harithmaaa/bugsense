import json
import urllib.error

import pytest

import ai_review
from ai_review import AiReviewError

CODE = "total = 0\nfor n in nums:\n    total += n\nprint(total / len(nums))\n"
GOOD = [
    {"line": 2, "severity": "High", "title": "nums is never defined", "explanation": "x", "fix": "y"},
    {"line": 4, "severity": "Medium", "title": "Division by zero", "explanation": "x", "fix": "y"},
]


class Fake:
    """Stands in for Gemini. Counts calls and remembers what it was sent."""

    def __init__(self, result=None, error=None):
        self.result, self.error, self.calls, self.codes = result if result is not None else GOOD, error, 0, []

    def __call__(self, code, *, api_key, model):
        self.calls += 1
        self.codes.append(code)
        if self.error:
            raise self.error
        return self.result


@pytest.fixture
def ai(app):
    fake = Fake()
    app.config.update(GEMINI_API_KEY="test-key-123", AI_REVIEW_FUNC=fake)
    return fake


def scan(client, code=CODE):
    r = client.post("/api/scan", json={"code": code, "filename": "a.py"})
    assert r.status_code == 201
    return r.get_json()["scan_id"]


def run(client, sid):
    return client.post(f"/api/scans/{sid}/ai-review")


# ---- Switched on / off ----------------------------------------------------


def test_status_off_without_key(client):
    assert client.get("/api/ai/status").get_json()["enabled"] is False


def test_status_on_with_key(client, ai):
    s = client.get("/api/ai/status").get_json()
    assert s["enabled"] is True and s["daily_limit"] == 10


def test_run_without_key_is_503_and_calls_nothing(app, client):
    fake = Fake()
    app.config["AI_REVIEW_FUNC"] = fake
    r = run(client, scan(client))
    assert r.status_code == 503 and fake.calls == 0


def test_status_needs_login(anon_client):
    assert anon_client.get("/api/ai/status").status_code == 401


# ---- Who can use it -------------------------------------------------------


def test_visitor_gets_401(anon_client, ai):
    assert anon_client.post("/api/scans/1/ai-review").status_code == 401
    assert anon_client.get("/api/scans/1/ai-review").status_code == 401
    assert ai.calls == 0


def test_other_users_scan_is_404_and_code_is_not_sent(client, other_client, ai):
    sid = scan(client)
    assert run(other_client, sid).status_code == 404
    assert other_client.get(f"/api/scans/{sid}/ai-review").status_code == 404
    assert ai.calls == 0


def test_only_the_saved_code_is_sent_not_request_text(client, ai):
    sid = scan(client)
    client.post(f"/api/scans/{sid}/ai-review", json={"code": "evil = 1", "source_code": "evil = 1"})
    assert ai.codes == [CODE]


# ---- Normal use -----------------------------------------------------------


def test_review_is_returned_and_saved(client, ai):
    sid = scan(client)
    assert client.get(f"/api/scans/{sid}/ai-review").get_json() == {"review": None}
    r = run(client, sid)
    assert r.status_code == 200
    review = r.get_json()["review"]
    assert [f["line"] for f in review["findings"]] == [2, 4]
    assert client.get(f"/api/scans/{sid}/ai-review").get_json()["review"]["findings"] == review["findings"]


def test_second_click_uses_saved_result(client, ai):
    sid = scan(client)
    run(client, sid)
    run(client, sid)
    run(client, sid)
    assert ai.calls == 1


def test_review_is_deleted_with_the_scan(app, client, ai):
    import database

    sid = scan(client)
    run(client, sid)
    assert client.delete(f"/api/scans/{sid}").status_code == 204
    assert database.get_ai_review(app.config["DATABASE"], sid) is None


def test_scan_results_do_not_change(client, ai):
    sid = scan(client)
    before = client.get(f"/api/scans/{sid}").get_json()
    run(client, sid)
    assert client.get(f"/api/scans/{sid}").get_json() == before


# ---- Limits ---------------------------------------------------------------


def test_too_long_code_is_refused(app, client, ai):
    app.config["AI_MAX_CHARS"] = 20
    r = run(client, scan(client))
    assert r.status_code == 413 and ai.calls == 0


def test_daily_limit(app, client, ai):
    app.config["AI_DAILY_LIMIT"] = 2
    ids = [scan(client, CODE + f"# {i}\n") for i in range(3)]
    assert run(client, ids[0]).status_code == 200
    assert run(client, ids[1]).status_code == 200
    r = run(client, ids[2])
    assert r.status_code == 429 and ai.calls == 2


def test_limit_is_per_user(app, client, other_client, ai):
    app.config["AI_DAILY_LIMIT"] = 1
    a, b = scan(client), scan(other_client)
    assert run(client, a).status_code == 200
    assert run(other_client, b).status_code == 200


def test_saved_result_does_not_use_up_the_limit(app, client, ai):
    app.config["AI_DAILY_LIMIT"] = 1
    sid = scan(client)
    for _ in range(4):
        assert run(client, sid).status_code == 200


# ---- Failures -------------------------------------------------------------


def test_provider_failure_is_502_and_not_saved_or_counted(app, client):
    app.config.update(GEMINI_API_KEY="test-key-123", AI_REVIEW_FUNC=Fake(error=AiReviewError("The AI service is busy.")), AI_DAILY_LIMIT=1)
    sid = scan(client)
    r = run(client, sid)
    assert r.status_code == 502 and "busy" in r.get_json()["error"]
    assert client.get(f"/api/scans/{sid}/ai-review").get_json() == {"review": None}
    app.config["AI_REVIEW_FUNC"] = Fake()
    assert run(client, sid).status_code == 200  # the failed try did not use the limit


def test_key_never_appears_in_responses(client, ai):
    sid = scan(client)
    for r in (client.get("/api/ai/status"), run(client, sid), client.get(f"/api/scans/{sid}/ai-review")):
        assert "test-key-123" not in r.get_data(as_text=True)


# ---- ai_review module -----------------------------------------------------


def reply(findings):
    text = findings if isinstance(findings, str) else json.dumps({"findings": findings})
    return json.dumps({"candidates": [{"content": {"parts": [{"text": text}]}}]}).encode()


def test_request_puts_key_in_header_not_url():
    url, headers, body = ai_review.build_request("x = 1\n", "SECRET", "gemini-flash-latest")
    assert "SECRET" not in url and "SECRET" not in body.decode()
    assert headers["x-goog-api-key"] == "SECRET"
    assert "gemini-flash-latest:generateContent" in url
    assert "1: x = 1" in body.decode()


def test_bad_items_are_dropped():
    raw = [
        {"line": 0, "severity": "High", "title": "t", "explanation": "e", "fix": "f"},      # line too small
        {"line": 99, "severity": "High", "title": "t", "explanation": "e", "fix": "f"},     # line does not exist
        {"line": True, "severity": "High", "title": "t", "explanation": "e", "fix": "f"},   # not a number
        {"line": "2", "severity": "High", "title": "t", "explanation": "e", "fix": "f"},    # text, not number
        {"line": 2, "severity": "High", "title": "", "explanation": "e", "fix": "f"},       # empty title
        {"line": 2, "severity": "High", "title": "t", "explanation": "e"},                  # no fix
        "not a dict",
        {"line": 2, "severity": "Critical!!", "title": "ok", "explanation": "e", "fix": "f"},
    ]
    out = ai_review.clean_findings(raw, 3)
    assert len(out) == 1 and out[0]["severity"] == "Low" and out[0]["line"] == 2


def test_duplicates_capped_sorted_and_clipped():
    raw = [{"line": 1, "severity": "Low", "title": "same", "explanation": "e", "fix": "f"}] * 3
    raw += [{"line": i % 5 + 1, "severity": "Medium", "title": f"t{i}", "explanation": "e" * 900, "fix": "f"} for i in range(30)]
    raw.append({"line": 2, "severity": "High", "title": "worst", "explanation": "e", "fix": "f"})
    out = ai_review.clean_findings(raw, 5)
    assert len(out) == ai_review.MAX_FINDINGS
    assert out[0]["severity"] == "High"
    assert all(len(f["explanation"]) <= 500 for f in out)
    assert sum(f["title"] == "same" for f in out) <= 1


def test_non_list_answer_gives_nothing():
    assert ai_review.clean_findings({"a": 1}, 5) == []
    assert ai_review.clean_findings(None, 5) == []


def test_html_in_answer_is_kept_as_plain_text_for_the_page_to_escape():
    out = ai_review.clean_findings(
        [{"line": 1, "severity": "Low", "title": "<img src=x onerror=1>", "explanation": "e", "fix": "f"}], 1
    )
    assert out[0]["title"] == "<img src=x onerror=1>"  # React shows it as text; see AiReview.jsx


def test_parse_fenced_json():
    payload = reply("```json\n" + json.dumps({"findings": GOOD}) + "\n```")
    assert len(ai_review.parse_response(payload, 4)) == 2


@pytest.mark.parametrize("payload", [b"not json", b"{}", json.dumps({"candidates": []}).encode(), reply("plain words")])
def test_unreadable_answers_raise(payload):
    with pytest.raises(AiReviewError):
        ai_review.parse_response(payload, 4)


def test_review_code_with_fake_http():
    seen = {}

    def post(url, headers, body, timeout):
        seen.update(url=url, timeout=timeout)
        return 200, reply(GOOD)

    out = ai_review.review_code(CODE, api_key="k", model="m", timeout=7, post=post)
    assert len(out) == 2 and seen["timeout"] == 7


@pytest.mark.parametrize("code,word", [(429, "busy"), (400, "rejected"), (403, "rejected"), (404, "model"), (500, "problem")])
def test_http_errors_become_friendly_messages(code, word):
    def post(url, headers, body, timeout):
        raise urllib.error.HTTPError(url, code, "x-secret-detail", {}, None)

    with pytest.raises(AiReviewError) as e:
        ai_review.review_code(CODE, api_key="k", model="m", post=post)
    assert word in str(e.value) and "x-secret-detail" not in str(e.value)


@pytest.mark.parametrize("exc", [urllib.error.URLError("down"), TimeoutError(), OSError("x")])
def test_network_errors_become_friendly_messages(exc):
    def post(url, headers, body, timeout):
        raise exc

    with pytest.raises(AiReviewError) as e:
        ai_review.review_code(CODE, api_key="k", model="m", post=post)
    assert "Could not reach" in str(e.value)