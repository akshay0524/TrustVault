from sqlalchemy import text

from app.extensions import db
from app.models import AuditLog, User
from app.services.audit import log_event, verify_chain


def make_user(name):
    user = User(username=name)
    user.set_password("password123")
    db.session.add(user)
    db.session.commit()
    return user


def add_events(user_id, actions):
    for action in actions:
        log_event(user_id, action)
        db.session.commit()


def row_ids():
    db.session.expire_all()
    return [r.id for r in db.session.query(AuditLog).order_by(AuditLog.id)]


def test_empty_log_is_valid(app):
    assert verify_chain() == (True, None)


def test_intact_chain_is_valid(app):
    alice = make_user("alice")
    add_events(alice.id, ["login", "upload", "share"])
    assert verify_chain() == (True, None)


def test_edited_row_is_detected(app):
    alice = make_user("alice")
    add_events(alice.id, ["login", "upload", "share"])
    target = row_ids()[1]
    db.session.execute(
        text("UPDATE audit_log SET action = 'view' WHERE id = :i"), {"i": target}
    )
    db.session.commit()
    db.session.expire_all()
    assert verify_chain() == (False, target)


def test_deleted_row_is_detected(app):
    alice = make_user("alice")
    add_events(alice.id, ["login", "upload", "share"])
    ids = row_ids()
    db.session.execute(text("DELETE FROM audit_log WHERE id = :i"), {"i": ids[1]})
    db.session.commit()
    db.session.expire_all()
    assert verify_chain() == (False, ids[2])