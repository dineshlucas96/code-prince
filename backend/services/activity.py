"""The one row per (student, problem) in explored_problems: attempted -> solved, never back. Race-safe."""
from sqlalchemy.dialects import mysql, sqlite
from sqlalchemy.orm import Session

from ..db import now
from ..models import explored_problems


def mark_explored(db: Session, user_id: int, problem_id: int, status: str) -> None:
    stamp = now()
    row = dict(user_id=user_id, problem_id=problem_id, status=status, created_at=stamp, updated_at=stamp)
    is_mysql = db.get_bind().dialect.name == "mysql"
    statement = (mysql if is_mysql else sqlite).insert(explored_problems).values(row)
    if status == "solved":
        update = dict(status=status, updated_at=stamp)
        statement = (statement.on_duplicate_key_update(update) if is_mysql else
                     statement.on_conflict_do_update(index_elements=["user_id", "problem_id"], set_=update))
    else:  # first attempt only: an existing (possibly solved) row is left untouched
        statement = statement.prefix_with("IGNORE") if is_mysql else statement.on_conflict_do_nothing()
    db.execute(statement)
