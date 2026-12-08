import io

from app.extensions import db
from app.models import AuditLog, Document, Share, User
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


def share_count():
    db.session.expire_all()
    return db.session.query(Share).count()


def audit_count(action):
    db.session.expire_all()
    return db.session.query(AuditLog).filter_by(action=action).count()


def doc_exists(doc_id):
    db.session.expire_all()
    return db.session.get(Document, doc_id) is not None


def test_owner_can_delete_and_history_survives(app):
    make_user("alice")
    owner = login_as(app, "alice")
    # upload through the real route, so a real "upload" audit row exists
    owner.post("/upload", data={"file": (io.BytesIO(b"hello"), "a.txt")},
               content_type="multipart/form-data")
    db.session.expire_all()
    doc_id = db.session.query(Document).one().id

    r = owner.post(f"/documents/{doc_id}/delete")
    assert r.status_code == 302
    assert not doc_exists(doc_id)
    assert owner.get(f"/documents/{doc_id}/view").status_code == 404

    db.session.expire_all()
    uploads = db.session.query(AuditLog).filter_by(document_id=doc_id, action="upload").count()
    deletes = db.session.query(AuditLog).filter_by(document_id=doc_id, action="delete").count()
    assert uploads == 1      # the history was NOT erased
    assert deletes == 1      # exactly one entry for the delete
    assert verify_chain()[0] is True


def test_delete_removes_shares(app):
    alice = make_user("alice")
    make_user("bob")
    doc_id = make_doc(alice).id
    owner = login_as(app, "alice")
    owner.post(f"/documents/{doc_id}/share", data={"username": "bob", "level": "VIEW"})
    assert share_count() == 1
    owner.post(f"/documents/{doc_id}/delete")
    assert share_count() == 0
    assert not doc_exists(doc_id)


def test_stranger_cannot_delete(app):
    alice = make_user("alice")
    make_user("bob")
    doc_id = make_doc(alice).id
    r = login_as(app, "bob").post(f"/documents/{doc_id}/delete")
    assert r.status_code == 404
    assert doc_exists(doc_id)
    assert audit_count("delete") == 0


def test_shared_user_cannot_delete(app):
    alice = make_user("alice")
    make_user("bob")
    doc_id = make_doc(alice).id
    login_as(app, "alice").post(
        f"/documents/{doc_id}/share", data={"username": "bob", "level": "DOWNLOAD"}
    )
    r = login_as(app, "bob").post(f"/documents/{doc_id}/delete")
    assert r.status_code == 403
    assert doc_exists(doc_id)
    assert audit_count("delete") == 0


def test_admin_can_delete_any_document(app):
    alice = make_user("alice")
    root = make_user("root", admin=True)
    doc_id, root_id = make_doc(alice).id, root.id
    r = login_as(app, "root").post(f"/documents/{doc_id}/delete")
    assert r.status_code == 302
    assert not doc_exists(doc_id)
    db.session.expire_all()
    row = db.session.query(AuditLog).filter_by(action="delete").one()
    assert row.actor_user_id == root_id


def test_delete_get_not_allowed(app):
    alice = make_user("alice")
    doc_id = make_doc(alice).id
    r = login_as(app, "alice").get(f"/documents/{doc_id}/delete")
    assert r.status_code == 405
    assert doc_exists(doc_id)


def test_delete_requires_login(app):
    c = app.test_client()
    r = c.post("/documents/00000000-0000-0000-0000-000000000001/delete")
    assert r.status_code == 302
    assert "/login" in r.headers["Location"]