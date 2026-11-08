from analyzer import analyze


def found(code):
    result = analyze(code)
    return [(f["line"], f["rule"]) for f in result["findings"]]


def rules_in(code):
    return [rule for _, rule in found(code)]


# ---- dangerous-call ----
def test_eval_is_flagged_as_high():
    finding = analyze("x = eval(user_input)\n")["findings"][0]
    assert finding["rule"] == "dangerous-call"
    assert finding["severity"] == "High"


def test_exec_is_flagged():
    assert rules_in("exec(code)\n") == ["dangerous-call"]


def test_literal_eval_is_not_flagged():
    assert rules_in("import ast\nx = ast.literal_eval('[1]')\n") == []


# ---- hardcoded-secret ----
def test_hardcoded_password_is_flagged():
    assert found('password = "admin123"\n') == [(1, "hardcoded-secret")]


def test_secret_from_environment_is_fine():
    assert rules_in('import os\npassword = os.environ["PW"]\n') == []


def test_empty_password_and_normal_names_are_fine():
    assert rules_in('password = ""\nusername = "bob"\n') == []


# ---- bare-except ----
def test_bare_except_is_flagged():
    code = "try:\n    run()\nexcept:\n    print('x')\n"
    assert found(code) == [(3, "bare-except")]


def test_empty_except_with_specific_error_is_flagged():
    code = "try:\n    run()\nexcept ValueError:\n    pass\n"
    assert found(code) == [(3, "bare-except")]


def test_handled_except_is_fine():
    code = "try:\n    run()\nexcept ValueError as e:\n    print(e)\n"
    assert rules_in(code) == []


# ---- mutable-default-argument ----
def test_mutable_defaults_are_flagged():
    assert found("def f(items=[]):\n    return items\n") == [
        (1, "mutable-default-argument")
    ]
    assert rules_in("def f(d={}):\n    return d\n") == ["mutable-default-argument"]


def test_safe_defaults_are_fine():
    code = "def f(a=None, b=5, c='x'):\n    return a, b, c\n"
    assert rules_in(code) == []


# ---- unclosed-file ----
def test_open_without_with_is_flagged():
    assert found("f = open('a.txt')\nf.read()\n") == [(1, "unclosed-file")]


def test_open_inside_with_is_fine():
    assert rules_in("with open('a.txt') as f:\n    f.read()\n") == []


# ---- identity-compare-literal ----
def test_is_with_string_or_number_is_flagged():
    assert found("x = 1\nif x is 'ready':\n    pass\n") == [
        (2, "identity-compare-literal")
    ]
    assert rules_in("y = 2\nif y is not 5:\n    pass\n") == [
        "identity-compare-literal"
    ]


def test_is_with_none_and_equality_are_fine():
    assert rules_in("a = None\nif a is None:\n    pass\n") == []
    assert rules_in("x = 1\nif x == 'ready':\n    pass\n") == []


# ---- unused-variable ----
def test_unused_variable_is_flagged():
    code = "def f(price):\n    tax = price * 2\n    return price\n"
    assert found(code) == [(2, "unused-variable")]


def test_used_and_underscore_variables_are_fine():
    code = "def f(price):\n    tax = price * 2\n    _x = 1\n    return tax\n"
    assert rules_in(code) == []


# ---- the runner ----
def test_findings_are_sorted_by_line():
    code = 'password = "abc"\ntry:\n    eval(x)\nexcept:\n    pass\n'
    lines = [f["line"] for f in analyze(code)["findings"]]
    assert lines == sorted(lines)


def test_every_finding_has_all_fields():
    finding = analyze('password = "abc"\n')["findings"][0]
    assert set(finding) == {"line", "rule", "severity", "message", "suggestion"}