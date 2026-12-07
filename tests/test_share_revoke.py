from app.extensions import db
from app.models import AuditLog, Document, Share, User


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


def test_owner_can_share_and_target_gets_access(app):
    alice, bob = make_user("alice"), make_user("bob")
    doc_id, bob_id = make_doc(alice).id, bob.id
    r = login_as(app, "alice").post(
        f"/documents/{doc_id}/share", data={"username": "bob", "level": "VIEW"}
    )
    assert r.status_code == 302
    bob_client = login_as(app, "bob")
    assert bob_client.get(f"/documents/{doc_id}/view").status_code == 200
    assert bob_client.get(f"/documents/{doc_id}/download").status_code == 403
    assert audit_count("share") == 1
    row = db.session.query(AuditLog).filter_by(action="share").one()
    assert row.target_user_id == bob_id and row.document_id == doc_id


def test_revoke_is_immediate_and_logged(app):
    alice, bob = make_user("alice"), make_user("bob")
    doc_id, bob_id = make_doc(alice).id, bob.id
    owner = login_as(app, "alice")
    owner.post(f"/documents/{doc_id}/share", data={"username": "bob", "level": "DOWNLOAD"})
    bob_client = login_as(app, "bob")
    url = f"/documents/{doc_id}/download"
    assert bob_client.get(url).status_code == 200
    r = owner.post(f"/documents/{doc_id}/revoke/{bob_id}")
    assert r.status_code == 302
    assert bob_client.get(url).status_code == 404
    assert bob_client.get(f"/documents/{doc_id}/view").status_code == 404
    assert share_count() == 0
    assert audit_count("revoke") == 1


def test_stranger_cannot_share_or_revoke(app):
    alice, bob, carol = make_user("alice"), make_user("bob"), make_user("carol")
    doc_id, bob_id = make_doc(alice).id, bob.id
    login_as(app, "alice").post(
        f"/documents/{doc_id}/share", data={"username": "bob", "level": "VIEW"}
    )
    c = login_as(app, "carol")
    assert c.get(f"/documents/{doc_id}/share").status_code == 404
    r = c.post(f"/documents/{doc_id}/share", data={"username": "carol", "level": "DOWNLOAD"})
    assert r.status_code == 404
    assert c.post(f"/documents/{doc_id}/revoke/{bob_id}").status_code == 404
    assert share_count() == 1
    assert audit_count("share") == 1
    assert audit_count("revoke") == 0


def test_download_user_cannot_share_or_revoke(app):
    alice, bob = make_user("alice"), make_user("bob")
    make_user("carol")
    doc_id, bob_id = make_doc(alice).id, bob.id
    login_as(app, "alice").post(
        f"/documents/{doc_id}/share", data={"username": "bob", "level": "DOWNLOAD"}
    )
    c = login_as(app, "bob")
    r = c.post(f"/documents/{doc_id}/share", data={"username": "carol", "level": "VIEW"})
    assert r.status_code == 403
    assert c.post(f"/documents/{doc_id}/revoke/{bob_id}").status_code == 403
    assert share_count() == 1
    assert c.get(f"/documents/{doc_id}/download").status_code == 200


def test_admin_can_share_and_revoke_for_others(app):
    alice, bob = make_user("alice"), make_user("bob")
    root = make_user("root", admin=True)
    doc_id, bob_id, root_id = make_doc(alice).id, bob.id, root.id
    admin = login_as(app, "root")
    admin.post(f"/documents/{doc_id}/share", data={"username": "bob", "level": "VIEW"})
    bob_client = login_as(app, "bob")
    assert bob_client.get(f"/documents/{doc_id}/view").status_code == 200
    admin.post(f"/documents/{doc_id}/revoke/{bob_id}")
    assert bob_client.get(f"/documents/{doc_id}/view").status_code == 404
    db.session.expire_all()
    actors = {r.actor_user_id for r in db.session.query(AuditLog).filter(
        AuditLog.action.in_(["share", "revoke"]))}
    assert actors == {root_id}


def test_resharing_updates_level_without_duplicate(app):
    alice = make_user("alice")
    make_user("bob")
    doc_id = make_doc(alice).id
    owner = login_as(app, "alice")
    owner.post(f"/documents/{doc_id}/share", data={"username": "bob", "level": "VIEW"})
    owner.post(f"/documents/{doc_id}/share", data={"username": "bob", "level": "DOWNLOAD"})
    assert share_count() == 1
    assert db.session.query(Share).one().level == "DOWNLOAD"
    assert audit_count("share") == 2


def test_bad_level_and_unknown_user_change_nothing(app):
    alice = make_user("alice")
    make_user("bob")
    doc_id = make_doc(alice).id
    owner = login_as(app, "alice")
    owner.post(f"/documents/{doc_id}/share", data={"username": "bob", "level": "ADMIN"})
    owner.post(f"/documents/{doc_id}/share", data={"username": "nobody", "level": "VIEW"})
    assert share_count() == 0
    assert audit_count("share") == 0


def test_share_routes_require_login(app):
    c = app.test_client()
    doc_id = "00000000-0000-0000-0000-000000000001"
    for r in (
        c.get(f"/documents/{doc_id}/share"),
        c.post(f"/documents/{doc_id}/share"),
        c.post(f"/documents/{doc_id}/revoke/1"),
    ):
        assert r.status_code == 302
        assert "/login" in r.headers["Location"]