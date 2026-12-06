from sqlalchemy import text

from app.extensions import db


def test_tests_use_the_test_database(app):
    name = db.session.execute(text("select current_database()")).scalar()
    assert name == "trustvault_test"