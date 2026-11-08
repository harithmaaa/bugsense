import ast

from analyzer.base import Rule


class UnusedVariableRule(Rule):
    name = "unused-variable"
    severity = "Low"

    def visit_FunctionDef(self, node):
        assigned = {}
        used = set()

        for child in ast.walk(node):
            if isinstance(child, ast.Assign):
                for target in child.targets:
                    if isinstance(target, ast.Name):
                        assigned.setdefault(target.id, child)
            elif isinstance(child, ast.Name) and isinstance(child.ctx, ast.Load):
                used.add(child.id)

        for name, assign_node in assigned.items():
            if name not in used and not name.startswith("_"):
                self.report(
                    assign_node,
                    f"'{name}' is given a value in '{node.name}' but "
                    "never used.",
                    "Remove it, or use it. If you ignore it on purpose, "
                    "start its name with an underscore.",
                )