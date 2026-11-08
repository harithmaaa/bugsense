"""Deliberately buggy program for testing BugSense.

Expected findings (line numbers matter for the tests):
  line 15  hardcoded-secret
  line 16  hardcoded-secret
  line 19  mutable-default-argument
  line 25  unclosed-file
  line 30  dangerous-call
  line 36  bare-except
  line 41  identity-compare-literal
  line 47  unused-variable
"""
import os

DB_PASSWORD = "admin123"
api_key = "sk-test-1234567890"


def add_item(item, items=[]):
    items.append(item)
    return items


def read_config(path):
    f = open(path)
    return f.read()


def run_command(user_input):
    return eval(user_input)


def safe_divide(a, b):
    try:
        return a / b
    except:
        pass


def check_status(status):
    if status is "ready":
        return True
    return False


def calculate(price):
    tax = price * 0.15
    return price