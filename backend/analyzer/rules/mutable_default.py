import ast

from analyzer.base import Rule


def is_mutable(default):
    if isinstance(default, (ast.List, ast.Dict, ast.Set)):
        return True
    return (
        isinstance(default, ast.Call)
        and isinstance(default.func, ast.Name)
        and default.func.id in ("list", "dict", "set")
    )


class MutableDefaultRule(Rule):
    name = "mutable-default-argument"
    severity = "Medium"

    def visit_FunctionDef(self, node):
        for default in node.args.defaults:
            if is_mutable(default):
                self.report(
                    default,
                    f"The default value in '{node.name}' is created once "
                    "and then shared by every call. Changes made in one "
                    "call show up in the next.",
                    "Use None as the default and create the list, dict or "
                    "set inside the function.",
                )
        self.generic_visit(node)