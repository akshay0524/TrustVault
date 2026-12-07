import mimetypes
import uuid
import io
from flask import Blueprint, abort, flash, redirect, render_template, send_file, url_for
from app.services.access import Access, get_access
from flask_login import current_user, login_required
from werkzeug.utils import secure_filename

from app.extensions import db
from app.forms import UploadForm
from app.models import Document, Share, User
from app.services.audit import log_event

bp = Blueprint("docs", __name__)

SAFE_TYPES = {"application/pdf", "image/png", "image/jpeg", "text/plain"}


@bp.route("/upload", methods=["GET", "POST"])
@login_required
def upload():
    form = UploadForm()
    if form.validate_on_submit():
        f = form.file.data
        data = f.read()
        if len(data) == 0:
            flash("That file is empty.")
            return render_template("upload.html", form=form)
        name = secure_filename(f.filename) or "file"
        guessed, _ = mimetypes.guess_type(name)
        content_type = guessed if guessed in SAFE_TYPES else "application/octet-stream"
        doc = Document(
            id=uuid.uuid4(),
            owner_id=current_user.id,
            filename=name,
            content_type=content_type,
            size=len(data),
            data=data,
        )
        db.session.add(doc)
        log_event(current_user.id, "upload", document_id=doc.id)
        db.session.commit()
        flash("Uploaded.")
        return redirect(url_for("docs.my_documents"))
    return render_template("upload.html", form=form)
def _load(doc_id, needed):
    doc = db.session.get(Document, doc_id)
    access = get_access(current_user, doc)
    if access == Access.NONE:
        abort(404)
    if access < needed:
        abort(403)
    return doc


def _serve(data, content_type, filename, as_attachment):
    resp = send_file(
        io.BytesIO(data),
        mimetype=content_type,
        as_attachment=as_attachment,
        download_name=filename,
        max_age=0,
    )
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Cache-Control"] = "no-store"
    return resp


@bp.route("/documents/<uuid:doc_id>/view")
@login_required
def view(doc_id):
    doc = _load(doc_id, Access.VIEW)
    data, ctype, name = doc.data, doc.content_type, doc.filename
    log_event(current_user.id, "view", document_id=doc.id)
    db.session.commit()
    if ctype not in SAFE_TYPES:
        return render_template("no_preview.html", name=name)
    return _serve(data, ctype, name, as_attachment=False)


@bp.route("/documents/<uuid:doc_id>/download")
@login_required
def download(doc_id):
    doc = _load(doc_id, Access.DOWNLOAD)
    data, ctype, name = doc.data, doc.content_type, doc.filename
    log_event(current_user.id, "download", document_id=doc.id)
    db.session.commit()
    return _serve(data, ctype, name, as_attachment=True)
@bp.route("/documents")
@login_required
def my_documents():
    docs = db.session.execute(
        db.select(Document)
        .filter_by(owner_id=current_user.id)
        .order_by(Document.created_at.desc())
    ).scalars().all()
    return render_template("my_documents.html", docs=docs)


@bp.route("/shared")
@login_required
def shared_with_me():
    rows = db.session.execute(
        db.select(Document, Share.level, User.username)
        .join(Share, Share.document_id == Document.id)
        .join(User, User.id == Document.owner_id)
        .where(Share.user_id == current_user.id)
        .order_by(Document.created_at.desc())
    ).all()
    return render_template("shared.html", rows=rows)