from enum import IntEnum

from app.extensions import db
from app.models import Share


class Access(IntEnum):
    NONE = 0
    VIEW = 1
    DOWNLOAD = 2
    OWNER = 3


LEVELS = {"VIEW": Access.VIEW, "DOWNLOAD": Access.DOWNLOAD}


def get_access(user, document):
    # no access
    if user is None or document is None:
        return Access.NONE
    if not getattr(user, "is_authenticated", False):
        return Access.NONE
    #  full control
    if user.is_admin or document.owner_id == user.id:
        return Access.OWNER
    # Everyone els ask the database, fresh, every time
    share = db.session.execute(
        db.select(Share).filter_by(document_id=document.id, user_id=user.id)
    ).scalar_one_or_none()
    if share is None:
        return Access.NONE
    # Unknown level text counts as NONE (fail closed)
    return LEVELS.get(share.level, Access.NONE)