import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app
from app.config import TestingConfig
from app.extensions import db as _db


@pytest.fixture()
def app():
    app = create_app(TestingConfig())
    with app.app_context():
        _db.create_all()
        yield app
        _db.session.remove()
        _db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def db(app):
    with app.app_context():
        yield _db


def auth_headers(client, phone="9000000000", password="password123", role="farmer"):
    """Register a user and return Authorization headers for it."""
    res = client.post(
        "/api/auth/register",
        json={
            "name": "Test User",
            "phone": phone,
            "password": password,
            "role": role,
        },
    )
    assert res.status_code in (200, 201), res.get_json()
    token = res.get_json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, res.get_json()["user"]
