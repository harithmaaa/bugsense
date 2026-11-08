import ast
from dataclasses import asdict, dataclass


@dataclass
class Finding:
    line: int
    rule: str
    severity: str      # "Low", "Medium" or "High"
    message: str       # why this is a problem
    suggestion: str    # how to fix it

    def to_dict(self):
        return asdict(self)


class Rule(ast.NodeVisitor):
    name = "base-rule"
    severity = "Low"

    def __init__(self):
        self.findings = []

    def report(self, node, message, suggestion):
        self.findings.append(
            Finding(
                line=node.lineno,
                rule=self.name,
                severity=self.severity,
                message=message,
                suggestion=suggestion,
            )
        )

    def run(self, tree):
        self.findings = []
        self.visit(tree)
        return self.findings