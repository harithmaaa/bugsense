import importlib
import pkgutil

from analyzer.base import Rule


def find_rules():
    rules = []
    for module_info in pkgutil.iter_modules(__path__):
        module = importlib.import_module(f"{__name__}.{module_info.name}")
        found = [
            value
            for value in vars(module).values()
            if isinstance(value, type)
            and issubclass(value, Rule)
            and value is not Rule
            and value.__module__ == module.__name__
        ]
        if not found:
            print(f"WARNING: {module_info.name}.py has no rule class. Is it saved?")
        rules.extend(found)
    return rules


ALL_RULES = find_rules()