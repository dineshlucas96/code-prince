"""Current user, role guards, access rules and rate limiting."""
from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .cache import cache
from .db import get_db
from .models import Course, CourseFaculty, Problem, User, course_user
from .security import fingerprint


class NotAuthenticated(Exception):
    pass


class Redirect(Exception):
    def __init__(self, url: str):
        self.url = url


def login(request: Request, user: User, remember: bool = False) -> None:
    session = request.state.session
    session.regenerate()
    # changing the password changes the fingerprint, which signs out every other session
    session["user_id"] = user.id
    session["auth"] = fingerprint(user.password)
    session["remember"] = remember
    request.state.user = user


def logout(request: Request) -> None:
    request.state.session.invalidate()
    request.state.user = None


def optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    session = request.state.session
    user = db.get(User, session["user_id"]) if session.get("user_id") else None
    if user and session.get("auth") != fingerprint(user.password):
        user = None
    request.state.user = user
    return user


def current_user(user: User | None = Depends(optional_user)) -> User:
    if user is None:
        raise NotAuthenticated()
    return user


def guest(user: User | None = Depends(optional_user)) -> None:
    if user is not None:
        raise Redirect("/dashboard")


def roles(*allowed: str):
    def check(user: User = Depends(current_user)) -> User:
        if user.role not in allowed:
            raise HTTPException(403, "Not allowed for your role.")
        return user
    return check


admin_only = roles("admin")


def accessible_course_ids(db: Session, user: User) -> set[int]:
    """Admins: every course. Faculty: courses assigned to them. Students: active courses they are enrolled in."""
    if user.role == "faculty":
        query = select(CourseFaculty.course_id).where(CourseFaculty.user_id == user.id)
    elif user.role == "admin":
        query = select(Course.id)
    else:
        query = select(Course.id).join(course_user, course_user.c.course_id == Course.id).where(
            course_user.c.user_id == user.id, Course.is_active.is_(True))
    return set(db.scalars(query))


def can_access_problem(db: Session, user: User, problem: Problem) -> bool:
    if user.role == "admin":
        return True
    if user.role != "faculty" and not problem.is_published:
        return False
    return problem.course_id in accessible_course_ids(db, user)


def find(db: Session, model, ident: int):
    row = db.get(model, ident)
    if row is None:
        raise HTTPException(404, "Not found.")
    return row


def throttle(key: str, limit: int, seconds: int = 60) -> None:
    if cache.hit(f"throttle:{key}", seconds) > limit:
        raise HTTPException(429, "Too Many Attempts.")
