import mimetypes
import uuid
import io
from flask import Blueprint, abort, current_app, flash, redirect, render_template, send_file, url_for
from app.services.access import Access, get_access
from flask_login import current_user, login_required
from werkzeug.utils import secure_filename
from app.extensions import db
from app.forms import ShareForm, UploadForm
from app.models import Document, Share, User , utcnow,AuditLog
from app.services.audit import log_event
from datetime import timedelta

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
DENIED_LIMIT = 20
DENIED_WINDOW = timedelta(minutes=10)


def _record_denied(doc_id):
    # always goes to the server log (Render), which is not tamper-evident
    current_app.logger.warning("access denied: user=%s doc=%s", current_user.id, doc_id)
    recent = db.session.query(AuditLog).filter(
        AuditLog.actor_user_id == current_user.id,
        AuditLog.action == "access_denied",
        AuditLog.timestamp >= utcnow() - DENIED_WINDOW,
    ).count()
    if recent >= DENIED_LIMIT:
        return  # cap reached: the table stays protected from flooding
    log_event(current_user.id, "access_denied", document_id=doc_id)
    db.session.commit()


def _load(doc_id, needed):
    doc = db.session.get(Document, doc_id)
    access = get_access(current_user, doc)
    if access == Access.NONE:
        _record_denied(doc_id)
        abort(404)
    if access < needed:
        _record_denied(doc_id)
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
@bp.route("/documents/<uuid:doc_id>/share", methods=["GET", "POST"])
@login_required
def share(doc_id):
    doc = _load(doc_id, Access.OWNER)   # only owner/admin gets past this line
    form = ShareForm()
    if form.validate_on_submit():
        username = form.username.data.strip().lower()
        target = db.session.execute(
            db.select(User).filter_by(username=username)
        ).scalar_one_or_none()
        if target is None:
            flash("No such user.")
        elif target.id == doc.owner_id:
            flash("The owner already has full access.")
        else:
            row = db.session.execute(
                db.select(Share).filter_by(document_id=doc.id, user_id=target.id)
            ).scalar_one_or_none()
            if row is not None:
                row.level = form.level.data
            else:
                db.session.add(
                    Share(document_id=doc.id, user_id=target.id, level=form.level.data)
                )
            log_event(current_user.id, "share", document_id=doc.id, target_user_id=target.id)
            db.session.commit()
            flash("Shared.")
            return redirect(url_for("docs.share", doc_id=doc_id))
    shares = db.session.execute(
        db.select(Share, User.username)
        .join(User, User.id == Share.user_id)
        .where(Share.document_id == doc.id)
    ).all()
    return render_template("share.html", doc=doc, form=form, shares=shares)


@bp.route("/documents/<uuid:doc_id>/revoke/<int:user_id>", methods=["POST"])
@login_required
def revoke(doc_id, user_id):
    doc = _load(doc_id, Access.OWNER)
    row = db.session.execute(
        db.select(Share).filter_by(document_id=doc.id, user_id=user_id)
    ).scalar_one_or_none()
    if row is None:
        abort(404)
    db.session.delete(row)
    log_event(current_user.id, "revoke", document_id=doc.id, target_user_id=user_id)
    db.session.commit()
    flash("Access revoked.")
    return redirect(url_for("docs.share", doc_id=doc_id))
@bp.route("/documents/<uuid:doc_id>/delete", methods=["POST"])
@login_required
def delete(doc_id):
    doc = _load(doc_id, Access.OWNER)   # 404 stranger, 403 below owner, admin passes
    log_event(current_user.id, "delete", document_id=doc.id)
    db.session.delete(doc)
    db.session.commit()                 # audit row + delete in ONE transaction
    flash("Document deleted.")
    return redirect(url_for("docs.my_documents"))