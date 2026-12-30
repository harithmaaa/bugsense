import pytest

import database
from dbtarget import new_target
from app import create_app

USER_A = {"name": "Test User", "email": "test@example.com", "password": "correct horse"}
USER_B = {"name": "Other User", "email": "other@example.com", "password": "battery staple"}


@pytest.fixture
def app(tmp_path):
    """An app with its own empty database for every test."""
    return create_app({"TESTING": True, "DATABASE": new_target(tmp_path, "test.db")})


@pytest.fixture
def anon_client(app):
    """A visitor who is not logged in."""
    return app.test_client()


@pytest.fixture
def client(app):
    """A logged-in user (the cookie is kept between requests)."""
    c = app.test_client()
    assert c.post("/api/auth/register", json=USER_A).status_code == 201
    return c


@pytest.fixture
def other_client(app):
    """A second, different logged-in user."""
    c = app.test_client()
    assert c.post("/api/auth/register", json=USER_B).status_code == 201
    return c


ADMIN = {"name": "Admin Person", "email": "admin@example.com", "password": "admin password 1"}


@pytest.fixture
def admin_client(app):
    """A logged-in admin. Admin rights can only be given directly in the database."""
    c = app.test_client()
    assert c.post("/api/auth/register", json=ADMIN).status_code == 201
    assert database.set_admin(app.config["DATABASE"], ADMIN["email"])
    return c