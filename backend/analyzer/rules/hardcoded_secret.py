import ast

from analyzer.base import Rule

SECRET_WORDS = (
    "password",
    "passwd",
    "pwd",
    "secret",
    "api_key",
    "apikey",
    "private_key",
    "access_token",
    "auth_token",
)


class HardcodedSecretRule(Rule):
    name = "hardcoded-secret"
    severity = "High"

    def visit_Assign(self, node):
        value_is_text = isinstance(node.value, ast.Constant) and isinstance(
            node.value.value, str
        )

        if value_is_text and node.value.value.strip():
            for target in node.targets:
                if isinstance(target, ast.Name):
                    if any(word in target.id.lower() for word in SECRET_WORDS):
                        self.report(
                            node,
                            f"'{target.id}' looks like a secret written "
                            "directly in the code. Anyone who can read the "
                            "code can read the secret.",
                            "Load it from an environment variable "
                            "(os.environ) or a config file that is not "
                            "shared.",
                        )
        self.generic_visit(node)