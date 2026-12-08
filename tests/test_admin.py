from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import User

PASSWORD = "a-long-test-password-123"


def get_user(username):
    db.session.expire_all()  # forget cached rows, read fresh from the database
    return User.query.filter_by(username=username).first()


def make_normal_user(username):
    user = User(username=username, password_hash=generate_password_hash(PASSWORD))
    db.session.add(user)
    db.session.commit()


def test_signup_cannot_make_admin(client):
    client.post("/signup", data={
        "username": "mallory",
        "password": PASSWORD,
        "confirm": PASSWORD,      # your signup form needs this
        "is_admin": "1",          # the attack: try to sneak this in
    })
    user = get_user("mallory")
    assert user is not None       # signup really worked
    assert not user.is_admin      # and the extra field was ignored


def test_create_admin_command(app, monkeypatch):
    monkeypatch.setenv("ADMIN_USERNAME", "boss")
    monkeypatch.setenv("ADMIN_PASSWORD", PASSWORD)
    result = app.test_cli_runner().invoke(args=["create-admin"])
    assert result.exit_code == 0
    user = get_user("boss")
    assert user.is_admin
    assert user.password_hash != PASSWORD


def test_create_admin_refuses_normal_user(app, monkeypatch):
    make_normal_user("boss")
    monkeypatch.setenv("ADMIN_USERNAME", "boss")
    monkeypatch.setenv("ADMIN_PASSWORD", PASSWORD)
    result = app.test_cli_runner().invoke(args=["create-admin"])
    assert result.exit_code != 0
    assert not get_user("boss").is_admin


def test_create_admin_needs_env(app, monkeypatch):
    monkeypatch.delenv("ADMIN_USERNAME", raising=False)
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    result = app.test_cli_runner().invoke(args=["create-admin"])
    assert result.exit_code != 0