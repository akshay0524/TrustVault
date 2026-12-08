import os

import pytest
from dotenv import load_dotenv
from flask import g
load_dotenv()
from sqlalchemy import text

from app.services.audit_guard import CREATE_STATEMENTS
from app import create_app
from app.extensions import db

TEST_URL = os.environ.get("TEST_DATABASE_URL")
REAL_URL = os.environ.get("DATABASE_URL")

# Safety lock: refuse to run against anything that isn't clearly a test DB
if not TEST_URL:
    pytest.exit("TEST_DATABASE_URL is not set. Refusing to run tests.")
if TEST_URL == REAL_URL or not TEST_URL.split("?")[0].endswith("_test"):
    pytest.exit("TEST_DATABASE_URL must differ from DATABASE_URL and end in _test.")


@pytest.fixture
def app():
    app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": TEST_URL,
        "WTF_CSRF_ENABLED": False,
        "SESSION_COOKIE_SECURE": False,
    })
    @app.before_request
    def _forget_cached_login():
        # Tests keep one app context open, so clear Flask-Login's cache per request,
        # like a real server does.
        g.pop("_login_user", None)
    with app.app_context():
        db.create_all()
        for statement in CREATE_STATEMENTS:
            db.session.execute(text(statement))
        db.session.commit()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()