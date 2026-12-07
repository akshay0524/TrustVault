import uuid

from app.extensions import db
from app.models import Document, Share, User


def make_user(name):
    user = User(username=name)
    user.set_password("password123")
    db.session.add(user)
    db.session.commit()
    return user


def make_doc(owner, filename):
    doc = Document(
        owner_id=owner.id, filename=filename, content_type="text/plain", size=1, data=b"x"
    )
    db.session.add(doc)
    db.session.commit()
    return doc


def login_as(app, name):
    c = app.test_client()
    c.post("/login", data={"username": name, "password": "password123"})
    return c


def test_my_documents_lists_only_own_files(app):
    alice, bob = make_user("alice"), make_user("bob")
    make_doc(alice, "alice_file.txt")
    make_doc(bob, "bob_file.txt")
    page = login_as(app, "alice").get("/documents").get_data(as_text=True)
    assert "alice_file.txt" in page
    assert "bob_file.txt" not in page


def test_shared_page_shows_only_shared_files_and_download_link_by_level(app):
    alice, bob = make_user("alice"), make_user("bob")
    view_doc = make_doc(alice, "viewonly.txt")
    dl_doc = make_doc(alice, "downloadable.txt")
    make_doc(alice, "private.txt")
    view_id, dl_id = view_doc.id, dl_doc.id
    db.session.add(Share(document_id=view_id, user_id=bob.id, level="VIEW"))
    db.session.add(Share(document_id=dl_id, user_id=bob.id, level="DOWNLOAD"))
    db.session.commit()
    page = login_as(app, "bob").get("/shared").get_data(as_text=True)
    assert "viewonly.txt" in page and "downloadable.txt" in page
    assert "private.txt" not in page
    assert f"/documents/{dl_id}/download" in page
    assert f"/documents/{view_id}/download" not in page


def test_list_pages_require_login(app):
    c = app.test_client()
    for url in ("/documents", "/shared"):
        r = c.get(url)
        assert r.status_code == 302
        assert "/login" in r.headers["Location"]