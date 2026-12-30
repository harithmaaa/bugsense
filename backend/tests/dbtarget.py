"""Lets the same tests run on SQLite (default) or on MySQL.

To run them on MySQL, create an empty database and set TEST_DATABASE_URL first:
    $env:TEST_DATABASE_URL="mysql://user:password@127.0.0.1:3306/bugsense_test"
    python -m pytest -q
WARNING: every table in that database is deleted at the start of each test.
"""

import os

import pytest

import database

MYSQL_URL = os.environ.get("TEST_DATABASE_URL")


def new_target(tmp_path, name="t.db"):
    """A fresh, empty database for one test."""
    if MYSQL_URL:
        database.reset_database(MYSQL_URL)
        return MYSQL_URL
    return str(tmp_path / name)


# For tests that build a database by hand with SQLite-only commands.
sqlite_only = pytest.mark.skipif(bool(MYSQL_URL), reason="builds an old SQLite file by hand")