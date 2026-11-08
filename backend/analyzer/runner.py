import ast
import logging

from .rules import ALL_RULES

log = logging.getLogger(__name__)

SEVERITY_ORDER = {"High": 0, "Medium": 1, "Low": 2}


def summarise(findings):
    by_severity = {"High": 0, "Medium": 0, "Low": 0}
    by_rule = {}
    for f in findings:
        by_severity[f.severity] += 1
        by_rule[f.rule] = by_rule.get(f.rule, 0) + 1
    return {"total": len(findings), "by_severity": by_severity, "by_rule": by_rule}


def analyze(source):
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError) as error:
        return {
            "ok": False,
            "error": {
                "message": getattr(error, "msg", None) or str(error),
                "line": getattr(error, "lineno", None),
                "column": getattr(error, "offset", None),
            },
            "findings": [],
            "summary": summarise([]),
        }

    findings = []
    for rule_class in ALL_RULES:
        try:
            findings.extend(rule_class().run(tree))
        except Exception:
            log.exception("Rule %s failed", rule_class.name)

    findings.sort(key=lambda f: (f.line, SEVERITY_ORDER[f.severity]))
    return {
        "ok": True,
        "error": None,
        "findings": [f.to_dict() for f in findings],
        "summary": summarise(findings),
    }