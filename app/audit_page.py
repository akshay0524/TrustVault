from flask import Blueprint, render_template
from flask_login import current_user, login_required
from sqlalchemy.orm import aliased

from app.extensions import db
from app.models import AuditLog, Document, User
from app.services.audit import verify_chain

bp = Blueprint("audit", __name__)


@bp.route("/audit")
@login_required
def audit_page():
    actor = aliased(User)
    target = aliased(User)
    query = (
        db.select(AuditLog, actor.username, target.username, Document.filename)
        .outerjoin(actor, actor.id == AuditLog.actor_user_id)
        .outerjoin(target, target.id == AuditLog.target_user_id)
        .outerjoin(Document, Document.id == AuditLog.document_id)
    )
    if not current_user.is_admin:
        mine_now = db.select(Document.id).where(Document.owner_id == current_user.id)
        mine_ever = db.select(AuditLog.document_id).where(
            AuditLog.actor_user_id == current_user.id,
            AuditLog.action == "upload",
        )
        query = query.where(
            AuditLog.document_id.in_(mine_now) | AuditLog.document_id.in_(mine_ever)
        )
    rows = db.session.execute(query.order_by(AuditLog.id.desc()).limit(200)).all()
    chain = verify_chain() if current_user.is_admin else None
    return render_template("audit.html", rows=rows, chain=chain)