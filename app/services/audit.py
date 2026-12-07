import hashlib
from datetime import timezone

from sqlalchemy import text

from app.extensions import db
from app.models import AuditLog, utcnow

GENESIS = "0" * 64


def compute_hash(prev_hash, actor_user_id, action, document_id, target_user_id, timestamp):
    ts = timestamp.astimezone(timezone.utc).isoformat()
    raw = "|".join([
        prev_hash,
        str(actor_user_id),
        action,
        str(document_id),
        str(target_user_id),
        ts,
    ])
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def log_event(actor_user_id, action, document_id=None, target_user_id=None):
    # Lock until this transaction ends, so two entries can't share one prev_hash
    db.session.execute(text("SELECT pg_advisory_xact_lock(7272)"))
    last = db.session.execute(
        db.select(AuditLog).order_by(AuditLog.id.desc()).limit(1)
    ).scalar_one_or_none()
    prev_hash = last.entry_hash if last else GENESIS
    ts = utcnow()
    entry = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        document_id=document_id,
        target_user_id=target_user_id,
        timestamp=ts,
        prev_hash=prev_hash,
        entry_hash=compute_hash(
            prev_hash, actor_user_id, action, document_id, target_user_id, ts
        ),
    )
    db.session.add(entry)
    return entry
def verify_chain():
    """Return (True, None) if the log is intact, else (False, id_of_first_bad_row)."""
    rows = db.session.execute(
        db.select(AuditLog).order_by(AuditLog.id)
    ).scalars().all()
    expected_prev = GENESIS
    for row in rows:
        if row.prev_hash != expected_prev:
            return False, row.id
        recomputed = compute_hash(
            row.prev_hash,
            row.actor_user_id,
            row.action,
            row.document_id,
            row.target_user_id,
            row.timestamp,
        )
        if row.entry_hash != recomputed:
            return False, row.id
        expected_prev = row.entry_hash
    return True, None