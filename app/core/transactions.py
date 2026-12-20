from collections.abc import Callable
from typing import TypeVar

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.services import ConflictError

T = TypeVar("T")


def commit_or_rollback(session: Session, operation: Callable[[], T]) -> T:
    try:
        result = operation()
        session.commit()
        return result
    except IntegrityError as error:
        session.rollback()
        raise ConflictError("A conflicting record already exists.") from error
    except Exception:
        session.rollback()
        raise
