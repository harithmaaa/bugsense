"""A clean program. BugSense should report nothing here."""
import ast
import os

DB_PASSWORD = os.environ.get("DB_PASSWORD", "")


def add_item(item, items=None):
    if items is None:
        items = []
    items.append(item)
    return items


def read_config(path):
    with open(path) as f:
        return f.read()


def parse_value(text):
    return ast.literal_eval(text)


def safe_divide(a, b):
    try:
        return a / b
    except ZeroDivisionError:
        return None


def check_status(status):
    return status == "ready" or status is None


def calculate(price):
    _unused = price * 0.15
    return price