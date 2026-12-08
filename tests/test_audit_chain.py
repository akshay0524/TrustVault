import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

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


def tamper(sql, params):
    # Simulates an attacker who owns the database and switches the trigger off
    db.session.execute(text("ALTER TABLE audit_log DISABLE TRIGGER USER"))
    db.session.execute(text(sql), params)
    db.session.execute(text("ALTER TABLE audit_log ENABLE TRIGGER USER"))
    db.session.commit()
    db.session.expire_all()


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
    tamper("UPDATE audit_log SET action = 'view' WHERE id = :i", {"i": target})
    assert verify_chain() == (False, target)


def test_deleted_row_is_detected(app):
    alice = make_user("alice")
    add_events(alice.id, ["login", "upload", "share"])
    ids = row_ids()
    tamper("DELETE FROM audit_log WHERE id = :i", {"i": ids[1]})
    assert verify_chain() == (False, ids[2])


def test_trigger_blocks_update(app):
    alice = make_user("alice")
    add_events(alice.id, ["login"])
    with pytest.raises(DBAPIError) as err:
        db.session.execute(text("UPDATE audit_log SET action = 'view'"))
    assert "append-only" in str(err.value)
    db.session.rollback()
    assert db.session.query(AuditLog).one().action == "login"


def test_trigger_blocks_delete(app):
    alice = make_user("alice")
    add_events(alice.id, ["login"])
    with pytest.raises(DBAPIError) as err:
        db.session.execute(text("DELETE FROM audit_log"))
    assert "append-only" in str(err.value)
    db.session.rollback()
    assert db.session.query(AuditLog).count() == 1


def test_trigger_blocks_truncate(app):
    alice = make_user("alice")
    add_events(alice.id, ["login"])
    with pytest.raises(DBAPIError) as err:
        db.session.execute(text("TRUNCATE audit_log"))
    assert "append-only" in str(err.value)
    db.session.rollback()
    assert db.session.query(AuditLog).count() == 1