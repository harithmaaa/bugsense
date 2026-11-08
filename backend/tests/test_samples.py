from pathlib import Path

from analyzer import analyze

SAMPLES = Path(__file__).parent.parent / "samples"


def read(name):
    return (SAMPLES / name).read_text(encoding="utf-8")


def test_buggy_sample_finds_all_known_bugs():
    result = analyze(read("buggy_sample.py"))
    found = [(f["line"], f["rule"]) for f in result["findings"]]
    assert found == [
        (15, "hardcoded-secret"),
        (16, "hardcoded-secret"),
        (19, "mutable-default-argument"),
        (25, "unclosed-file"),
        (30, "dangerous-call"),
        (36, "bare-except"),
        (41, "identity-compare-literal"),
        (47, "unused-variable"),
    ]


def test_clean_sample_has_no_findings():
    result = analyze(read("clean_sample.py"))
    assert result["findings"] == []


def test_syntax_error_is_reported_not_raised():
    result = analyze("def broken(:")
    assert result["ok"] is False
    assert result["findings"] == []