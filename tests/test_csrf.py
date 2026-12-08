import re

from app.extensions import db
from app.models import Document, User


def make_user(name):
    user = User(username=name)
    user.set_password("password123")
    db.session.add(user)
    db.session.commit()
    return user


def make_doc(owner):
    doc = Document(
        owner_id=owner.id, filename="a.txt", content_type="text/plain", size=6, data=b"secret"
    )
    db.session.add(doc)
    db.session.commit()
    return doc


def login_as(app, name):
    c = app.test_client()
    c.post("/login", data={"username": name, "password": "password123"})
    return c


def doc_exists(doc_id):
    db.session.expire_all()
    return db.session.get(Document, doc_id) is not None


def test_post_without_token_is_rejected(app):
    alice = make_user("alice")
    doc_id = make_doc(alice).id
    owner = login_as(app, "alice")          # logged in while CSRF is still off
    app.config["WTF_CSRF_ENABLED"] = True   # now switch protection ON
    assert owner.post(f"/documents/{doc_id}/delete").status_code == 400
    assert doc_exists(doc_id)               # nothing was deleted
    assert owner.post("/logout").status_code == 400
    assert owner.get("/documents").status_code == 200   # still logged in


def test_post_with_forged_token_is_rejected(app):
    alice = make_user("alice")
    doc_id = make_doc(alice).id
    owner = login_as(app, "alice")
    app.config["WTF_CSRF_ENABLED"] = True
    r = owner.post(f"/documents/{doc_id}/delete", data={"csrf_token": "forged"})
    assert r.status_code == 400
    assert doc_exists(doc_id)


def test_post_with_real_token_works(app):
    alice = make_user("alice")
    doc_id = make_doc(alice).id
    owner = login_as(app, "alice")
    app.config["WTF_CSRF_ENABLED"] = True
    page = owner.get("/documents").get_data(as_text=True)
    token = re.search(r'name="csrf_token" value="([^"]+)"', page).group(1)
    r = owner.post(f"/documents/{doc_id}/delete", data={"csrf_token": token})
    assert r.status_code == 302
    assert not doc_exists(doc_id)