import uuid

from app.extensions import db
from app.models import AuditLog, Document, Share, User


def make_user(name):
    user = User(username=name)
    user.set_password("password123")
    db.session.add(user)
    db.session.commit()
    return user


def make_doc(owner, content_type="text/plain", data=b"secret text", filename="a.txt"):
    doc = Document(
        owner_id=owner.id,
        filename=filename,
        content_type=content_type,
        size=len(data),
        data=data,
    )
    db.session.add(doc)
    db.session.commit()
    return doc


def add_share(doc, user, level):
    share = Share(document_id=doc.id, user_id=user.id, level=level)
    db.session.add(share)
    db.session.commit()
    return share


def login_as(app, name):
    c = app.test_client()
    c.post("/login", data={"username": name, "password": "password123"})
    return c


def test_stranger_gets_404_on_view_and_download(app):
    alice, _ = make_user("alice"), make_user("bob")
    doc = make_doc(alice)
    bob = login_as(app, "bob")
    assert bob.get(f"/documents/{doc.id}/view").status_code == 404
    assert bob.get(f"/documents/{doc.id}/download").status_code == 404


def test_guessed_id_gets_404(app):
    make_user("bob")
    bob = login_as(app, "bob")
    assert bob.get(f"/documents/{uuid.uuid4()}/view").status_code == 404


def test_owner_can_view_and_download(app):
    alice = make_user("alice")
    doc = make_doc(alice)
    c = login_as(app, "alice")
    assert c.get(f"/documents/{doc.id}/view").status_code == 200
    r = c.get(f"/documents/{doc.id}/download")
    assert r.status_code == 200
    assert r.data == b"secret text"
    assert "attachment" in r.headers["Content-Disposition"]
    assert r.headers["X-Content-Type-Options"] == "nosniff"


def test_view_share_cannot_download(app):
    alice, bob_user = make_user("alice"), make_user("bob")
    doc = make_doc(alice)
    add_share(doc, bob_user, "VIEW")
    bob = login_as(app, "bob")
    assert bob.get(f"/documents/{doc.id}/view").status_code == 200
    assert bob.get(f"/documents/{doc.id}/download").status_code == 403


def test_download_share_can_download(app):
    alice, bob_user = make_user("alice"), make_user("bob")
    doc = make_doc(alice)
    add_share(doc, bob_user, "DOWNLOAD")
    bob = login_as(app, "bob")
    assert bob.get(f"/documents/{doc.id}/download").data == b"secret text"


def test_revoked_share_fails_immediately(app):
    alice, bob_user = make_user("alice"), make_user("bob")
    doc = make_doc(alice)
    share = add_share(doc, bob_user, "DOWNLOAD")
    bob = login_as(app, "bob")
    url = f"/documents/{doc.id}/download"
    assert bob.get(url).status_code == 200
    db.session.delete(share)
    db.session.commit()
    assert bob.get(url).status_code == 404


def test_view_and_download_each_log_one_row(app):
    alice = make_user("alice")
    doc = make_doc(alice)
    doc_id = doc.id
    c = login_as(app, "alice")
    c.get(f"/documents/{doc_id}/view")
    c.get(f"/documents/{doc_id}/download")
    q = db.session.query(AuditLog)
    assert q.filter_by(action="view", document_id=doc_id).count() == 1
    assert q.filter_by(action="download", document_id=doc_id).count() == 1


def test_logged_out_is_redirected(app):
    r = app.test_client().get(f"/documents/{uuid.uuid4()}/view")
    assert r.status_code == 302
    assert "/login" in r.headers["Location"]


def test_unpreviewable_type_is_not_sent_on_view(app):
    alice, bob_user = make_user("alice"), make_user("bob")
    doc = make_doc(alice, content_type="application/octet-stream", data=b"BINARYSECRET")
    add_share(doc, bob_user, "VIEW")
    bob = login_as(app, "bob")
    r = bob.get(f"/documents/{doc.id}/view")
    assert r.status_code == 200
    assert b"BINARYSECRET" not in r.data