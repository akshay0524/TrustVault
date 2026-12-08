import io
import uuid

from app.documents import DENIED_LIMIT
from app.extensions import db
from app.models import AuditLog, Document, User
from app.services.audit import verify_chain


def make_user(name, admin=False):
    user = User(username=name, is_admin=admin)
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


def denied_rows():
    db.session.expire_all()
    return db.session.query(AuditLog).filter_by(action="access_denied").all()


def test_stranger_denial_is_logged(app):
    alice, bob = make_user("alice"), make_user("bob")
    doc_id, bob_id = make_doc(alice).id, bob.id
    r = login_as(app, "bob").get(f"/documents/{doc_id}/view")
    assert r.status_code == 404
    rows = denied_rows()
    assert len(rows) == 1
    assert rows[0].actor_user_id == bob_id and rows[0].document_id == doc_id


def test_too_low_level_denial_is_logged(app):
    alice, bob = make_user("alice"), make_user("bob")
    doc_id, bob_id = make_doc(alice).id, bob.id
    login_as(app, "alice").post(
        f"/documents/{doc_id}/share", data={"username": "bob", "level": "VIEW"}
    )
    r = login_as(app, "bob").get(f"/documents/{doc_id}/download")
    assert r.status_code == 403
    rows = denied_rows()
    assert len(rows) == 1 and rows[0].actor_user_id == bob_id


def test_guessed_id_denial_is_logged(app):
    make_user("alice")
    guessed = uuid.uuid4()
    r = login_as(app, "alice").get(f"/documents/{guessed}/view")
    assert r.status_code == 404
    rows = denied_rows()
    assert len(rows) == 1 and rows[0].document_id == guessed


def test_allowed_actions_log_no_denial(app):
    alice = make_user("alice")
    doc_id = make_doc(alice).id
    owner = login_as(app, "alice")
    assert owner.get(f"/documents/{doc_id}/view").status_code == 200
    assert owner.get(f"/documents/{doc_id}/download").status_code == 200
    assert denied_rows() == []


def test_flooding_is_capped_but_still_denied(app):
    make_user("alice")
    c = login_as(app, "alice")
    for _ in range(DENIED_LIMIT + 3):
        assert c.get(f"/documents/{uuid.uuid4()}/view").status_code == 404
    assert len(denied_rows()) == DENIED_LIMIT      # table not flooded
    db.session.expire_all()
    assert verify_chain()[0] is True


def test_owner_sees_probing_of_own_document_others_do_not(app):
    alice, bob = make_user("alice"), make_user("bob")
    make_user("carol")
    doc_id = make_doc(alice).id
    login_as(app, "bob").get(f"/documents/{doc_id}/view")
    page = login_as(app, "alice").get("/audit").get_data(as_text=True)
    assert "access_denied" in page and "bob" in page
    carol = login_as(app, "carol").get("/audit").get_data(as_text=True)
    assert "access_denied" not in carol