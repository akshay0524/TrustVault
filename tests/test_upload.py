import io

from app.extensions import db
from app.models import AuditLog, Document, Share


def signup_and_login(client, username="alice", password="password123"):
    client.post("/signup", data={"username": username, "password": password, "confirm": password})
    client.post("/login", data={"username": username, "password": password})


def test_upload_is_private_and_logged(client):
    signup_and_login(client)
    response = client.post(
        "/upload",
        data={"file": (io.BytesIO(b"hello"), "notes.txt")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert "Uploaded." in response.get_data(as_text=True)
    doc = db.session.execute(db.select(Document)).scalar_one()
    assert db.session.query(Share).count() == 0
    rows = db.session.query(AuditLog).filter_by(action="upload", document_id=doc.id).count()
    assert rows == 1


def test_upload_requires_login(client):
    response = client.get("/upload")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]