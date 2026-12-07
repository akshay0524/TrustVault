from app.extensions import db
from app.models import Document, Share, User
from app.services.access import Access, get_access


def make_user(name, admin=False):
    user = User(username=name, is_admin=admin)
    user.set_password("password123")
    db.session.add(user)
    db.session.commit()
    return user


def make_doc(owner):
    doc = Document(
        owner_id=owner.id, filename="a.txt", content_type="text/plain", size=1, data=b"x"
    )
    db.session.add(doc)
    db.session.commit()
    return doc


def test_owner_has_owner_access(app):
    alice = make_user("alice")
    assert get_access(alice, make_doc(alice)) == Access.OWNER


def test_stranger_has_no_access(app):
    alice, bob = make_user("alice"), make_user("bob")
    assert get_access(bob, make_doc(alice)) == Access.NONE


def test_admin_has_full_access(app):
    alice, root = make_user("alice"), make_user("root", admin=True)
    assert get_access(root, make_doc(alice)) == Access.OWNER


def test_view_share_gives_view(app):
    alice, bob = make_user("alice"), make_user("bob")
    doc = make_doc(alice)
    db.session.add(Share(document_id=doc.id, user_id=bob.id, level="VIEW"))
    db.session.commit()
    assert get_access(bob, doc) == Access.VIEW


def test_download_share_gives_download(app):
    alice, bob = make_user("alice"), make_user("bob")
    doc = make_doc(alice)
    db.session.add(Share(document_id=doc.id, user_id=bob.id, level="DOWNLOAD"))
    db.session.commit()
    assert get_access(bob, doc) == Access.DOWNLOAD


def test_revoke_takes_effect_immediately(app):
    alice, bob = make_user("alice"), make_user("bob")
    doc = make_doc(alice)
    share = Share(document_id=doc.id, user_id=bob.id, level="DOWNLOAD")
    db.session.add(share)
    db.session.commit()
    assert get_access(bob, doc) == Access.DOWNLOAD
    db.session.delete(share)
    db.session.commit()
    assert get_access(bob, doc) == Access.NONE


def test_missing_user_or_document_is_none(app):
    alice = make_user("alice")
    assert get_access(None, make_doc(alice)) == Access.NONE
    assert get_access(alice, None) == Access.NONE