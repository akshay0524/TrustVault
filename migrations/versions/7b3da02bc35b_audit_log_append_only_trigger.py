"""audit_log append-only trigger

Revision ID: 7b3da02bc35b
Revises: 109639d73682
Create Date: 2026-12-07 13:30:24.453750

"""
from alembic import op
import sqlalchemy as sa
from app.services.audit_guard import CREATE_STATEMENTS, DROP_STATEMENTS

# revision identifiers, used by Alembic.
revision = '7b3da02bc35b'
down_revision = '109639d73682'
branch_labels = None
depends_on = None


def upgrade():
    for statement in CREATE_STATEMENTS:
        op.execute(statement)


def downgrade():
    for statement in DROP_STATEMENTS:
        op.execute(statement)
