from app.extensions import db
from app.models import AuditLog, User


def signup(client, username="alice", password="password123"):
    return client.post(
        "/signup",
        data={"username": username, "password": password, "confirm": password},
        follow_redirects=True,
    )


def login(client, username="alice", password="password123"):
    return client.post(
        "/login",
        data={"username": username, "password": password},
        follow_redirects=True,
    )


def test_signup_stores_hash_not_password(client):
    signup(client)
    user = db.session.execute(db.select(User).filter_by(username="alice")).scalar_one()
    assert user.password_hash != "password123"
    assert user.password_hash.startswith("scrypt:")


def test_duplicate_username_rejected(client):
    signup(client)
    page = signup(client).get_data(as_text=True)
    assert "That username is taken." in page
    assert db.session.query(User).count() == 1


def test_login_success_writes_one_audit_row(client):
    signup(client)
    page = login(client).get_data(as_text=True)
    assert "Logged in." in page
    rows = db.session.query(AuditLog).filter_by(action="login").count()
    assert rows == 1


def test_login_errors_are_generic(client):
    signup(client)
    wrong_password = login(client, password="wrongpass1").get_data(as_text=True)
    unknown_user = login(client, username="nobody").get_data(as_text=True)
    assert "Invalid username or password." in wrong_password
    assert "Invalid username or password." in unknown_user


def test_logout_get_is_not_allowed(client):
    assert client.get("/logout").status_code == 405


def test_logged_out_user_is_redirected_to_login(client):
    response = client.post("/logout")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_logout_works_when_logged_in(client):
    signup(client)
    login(client)
    page = client.post("/logout", follow_redirects=True).get_data(as_text=True)
    assert "Logged out." in page