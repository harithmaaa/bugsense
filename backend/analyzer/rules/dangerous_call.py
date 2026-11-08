import ast

from analyzer.base import Rule


class DangerousCallRule(Rule):
    name = "dangerous-call"
    severity = "High"

    def visit_Call(self, node):
        if isinstance(node.func, ast.Name) and node.func.id in ("eval", "exec"):
            self.report(
                node,
                f"{node.func.id}() runs any text as code. If the text comes "
                "from a user, an attacker can run their own commands.",
                "Avoid it. Use ast.literal_eval() for plain data.",
            )
        self.generic_visit(node)