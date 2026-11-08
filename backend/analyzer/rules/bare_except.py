import ast

from analyzer.base import Rule


class BareExceptRule(Rule):
    name = "bare-except"
    severity = "Medium"

    def visit_ExceptHandler(self, node):
        only_pass = all(isinstance(stmt, ast.Pass) for stmt in node.body)

        if node.type is None:
            self.report(
                node,
                "A bare 'except:' catches every error, including Ctrl+C, "
                "and hides real bugs.",
                "Catch the specific error you expect, for example "
                "'except ValueError:'.",
            )
        elif only_pass:
            self.report(
                node,
                "This except block does nothing, so the error is hidden.",
                "Log the error or handle it.",
            )
        self.generic_visit(node)