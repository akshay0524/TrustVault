import io

from app.extensions import db
from app.models import AuditLog, User


def make_user(name, admin=False):
    user = User(username=name, is_admin=admin)
    user.set_password("password123")
    db.session.add(user)
    db.session.commit()
    return user


def login_as(app, name):
    c = app.test_client()
    c.post("/login", data={"username": name, "password": "password123"})
    return c


def upload(client, filename):
    return client.post(
        "/upload",
        data={"file": (io.BytesIO(b"hello"), filename)},
        content_type="multipart/form-data",
    )


def first_doc_id(filename):
    from app.models import Document
    db.session.expire_all()
    return db.session.query(Document).filter_by(filename=filename).one().id


def test_owner_sees_only_own_documents_trail(app):
    make_user("alice"), make_user("bob"), make_user("carol")
    alice, bob = login_as(app, "alice"), login_as(app, "bob")
    upload(alice, "alice.txt")
    upload(bob, "bob.txt")
    page = alice.get("/audit").get_data(as_text=True)
    assert "alice.txt" in page
    assert "bob.txt" not in page
    assert "Chain check" not in page          # chain status is admin-only
    carol = login_as(app, "carol").get("/audit").get_data(as_text=True)
    assert "alice.txt" not in carol and "bob.txt" not in carol


def test_shared_user_does_not_see_owners_trail(app):
    make_user("alice"), make_user("bob")
    alice = login_as(app, "alice")
    upload(alice, "alice.txt")
    doc_id = first_doc_id("alice.txt")
    alice.post(f"/documents/{doc_id}/share", data={"username": "bob", "level": "DOWNLOAD"})
    page = login_as(app, "bob").get("/audit").get_data(as_text=True)
    assert "alice.txt" not in page


def test_admin_sees_everything_and_chain_status(app):
    make_user("alice"), make_user("bob"), make_user("root", admin=True)
    upload(login_as(app, "alice"), "alice.txt")
    upload(login_as(app, "bob"), "bob.txt")
    page = login_as(app, "root").get("/audit").get_data(as_text=True)
    assert "alice.txt" in page and "bob.txt" in page
    assert "Chain check: intact" in page


def test_history_of_deleted_document_stays_visible_to_owner(app):
    make_user("alice"), make_user("root", admin=True)
    alice = login_as(app, "alice")
    upload(alice, "alice.txt")
    doc_id = first_doc_id("alice.txt")
    alice.post(f"/documents/{doc_id}/delete")
    for client in (alice, login_as(app, "root")):
        page = client.get("/audit").get_data(as_text=True)
        assert "(deleted)" in page
        assert "upload" in page and "delete" in page


def test_audit_page_is_read_only(app):
    make_user("alice")
    alice = login_as(app, "alice")
    upload(alice, "alice.txt")
    db.session.expire_all()
    before = db.session.query(AuditLog).count()
    for method in (alice.post, alice.put, alice.patch, alice.delete):
        assert method("/audit").status_code == 405
    db.session.expire_all()
    assert db.session.query(AuditLog).count() == before


def test_audit_page_requires_login(app):
    r = app.test_client().get("/audit")
    assert r.status_code == 302
    assert "/login" in r.headers["Location"]