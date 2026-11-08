import ast

from analyzer.base import Rule


def is_risky_literal(node):
    return isinstance(node, ast.Constant) and type(node.value) in (
        str,
        bytes,
        int,
        float,
    )


class IdentityCompareRule(Rule):
    name = "identity-compare-literal"
    severity = "Medium"

    def visit_Compare(self, node):
        left = node.left
        for op, right in zip(node.ops, node.comparators):
            if isinstance(op, (ast.Is, ast.IsNot)):
                if is_risky_literal(left) or is_risky_literal(right):
                    self.report(
                        node,
                        "'is' checks if two names point to the same object, "
                        "not if the values are equal. Comparing with a "
                        "string or number can give the wrong answer.",
                        "Use '==' or '!=' to compare values. Keep 'is' for "
                        "None, True and False.",
                    )
                    break
            left = right
        self.generic_visit(node)