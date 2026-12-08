import io

from app.extensions import db
from app.models import AuditLog, Document, User

PAGE = b"<script>alert('XSS')</script>"


def make_user(name):
    user = User(username=name)
    user.set_password("password123")
    db.session.add(user)
    db.session.commit()
    return user


def login_as(app, name):
    c = app.test_client()
    c.post("/login", data={"username": name, "password": "password123"})
    return c


def upload_html(client):
    # the third item in the tuple is the content type the BROWSER claims
    return client.post(
        "/upload",
        data={"file": (io.BytesIO(PAGE), "evil.html", "text/html")},
        content_type="multipart/form-data",
    )


def only_doc():
    db.session.expire_all()
    return db.session.query(Document).one()


def test_html_upload_is_stored_as_octet_stream(app):
    make_user("alice")
    upload_html(login_as(app, "alice"))
    assert only_doc().content_type == "application/octet-stream"   # the claimed text/html was ignored


def test_html_upload_is_never_rendered_on_view(app):
    make_user("alice")
    owner = login_as(app, "alice")
    upload_html(owner)
    doc_id = only_doc().id
    r = owner.get(f"/documents/{doc_id}/view")
    assert r.status_code == 200
    assert PAGE not in r.data          # the uploaded bytes are not sent at all


def test_html_upload_downloads_as_attachment(app):
    make_user("alice")
    owner = login_as(app, "alice")
    upload_html(owner)
    doc_id = only_doc().id
    r = owner.get(f"/documents/{doc_id}/download")
    assert r.status_code == 200
    assert r.mimetype == "application/octet-stream"
    assert r.headers["Content-Disposition"].startswith("attachment")
    assert r.headers["X-Content-Type-Options"] == "nosniff"


def test_oversize_upload_is_rejected(app):
    make_user("alice")
    owner = login_as(app, "alice")
    big = io.BytesIO(b"x" * (5 * 1024 * 1024 + 1))     # 1 byte over the limit
    r = owner.post("/upload", data={"file": (big, "big.txt")},
                   content_type="multipart/form-data")
    assert r.status_code == 413
    db.session.expire_all()
    assert db.session.query(Document).count() == 0     # nothing stored
    assert db.session.query(AuditLog).filter_by(action="upload").count() == 0   # nothing logged