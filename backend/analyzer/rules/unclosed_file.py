import ast

from analyzer.base import Rule


class UnclosedFileRule(Rule):
    name = "unclosed-file"
    severity = "Medium"

    def __init__(self):
        super().__init__()
        self.safe_calls = set()

    def visit_With(self, node):
        for item in node.items:
            self.safe_calls.add(id(item.context_expr))
        self.generic_visit(node)

    def visit_Call(self, node):
        is_open = isinstance(node.func, ast.Name) and node.func.id == "open"

        if is_open and id(node) not in self.safe_calls:
            self.report(
                node,
                "The file is opened without a 'with' block. If an error "
                "happens before close() runs, the file stays open.",
                "Write 'with open(...) as f:' so Python closes the file "
                "for you.",
            )
        self.generic_visit(node)