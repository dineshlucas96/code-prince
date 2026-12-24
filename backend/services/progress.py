"""Solved-problem statistics shared by the admin, faculty and student dashboards."""
import csv
import io
from datetime import timedelta

from fastapi import Response
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session

from ..db import now
from ..models import CourseFaculty, Problem, Submission, User, course_user, explored_problems, faculty_student

LEVELS = ("easy", "medium", "hard", "total")


def enrolled_in(course_id: int):
    return User.id.in_(select(course_user.c.user_id).where(course_user.c.course_id == course_id))


def students():
    return select(User).where(User.role == "student")


def students_of_faculty(db: Session, faculty: User, course_id: int | None = None):
    """Students a faculty member is responsible for (explicit mapping, or matching a course assignment)."""
    query = select(CourseFaculty).where(CourseFaculty.user_id == faculty.id)
    if course_id:
        query = query.where(CourseFaculty.course_id == course_id)

    mapped = select(faculty_student.c.student_id).where(faculty_student.c.faculty_id == faculty.id)
    if course_id:
        mapped = mapped.where(faculty_student.c.student_id.in_(
            select(course_user.c.user_id).where(course_user.c.course_id == course_id)))
    conditions = [User.id.in_(mapped)]

    for a in db.scalars(query):
        match = [enrolled_in(a.course_id)]
        for column in ("dept", "year", "section"):
            value = getattr(a, column)
            if value not in (None, ""):
                match.append(getattr(User, column) == value)
        conditions.append(and_(*match))
    return students().where(or_(*conditions))


def apply_filters(query, filters: dict):
    """The year / dept / section / search filters used on the admin and faculty tables."""
    if filters.get("year"):
        query = query.where(User.year == filters["year"])
    for column in ("dept", "section"):
        if filters.get(column):
            query = query.where(getattr(User, column) == filters[column])
    if term := filters.get("search"):
        query = query.where(or_(*(c.contains(term, autoescape=True) for c in (User.name, User.reg_no, User.email))))
    return query


def filter_options(db: Session, query) -> dict:
    """Distinct values for the filter dropdowns."""
    rows = list(db.scalars(query))

    def unique(column):
        return sorted({getattr(r, column) for r in rows if getattr(r, column) not in (None, "")})

    return {"years": unique("year"), "depts": unique("dept"), "sections": unique("section")}


def with_counts(db: Session, users: list[User], course_id: int | None = None) -> list[dict]:
    """Attach easy/medium/hard/total solved counts to each student."""
    query = (select(explored_problems.c.user_id, Problem.difficulty_id, func.count())
             .join(Problem, Problem.id == explored_problems.c.problem_id)
             .where(explored_problems.c.status == "solved",
                    explored_problems.c.user_id.in_([u.id for u in users]))
             .group_by(explored_problems.c.user_id, Problem.difficulty_id))
    if course_id:
        query = query.where(Problem.course_id == course_id)
    counts: dict[int, dict[int, int]] = {}
    for user_id, difficulty, n in db.execute(query):
        counts.setdefault(user_id, {})[difficulty] = n

    rows = []
    for u in users:
        by = counts.get(u.id, {})
        easy, medium, hard = by.get(1, 0), by.get(2, 0), by.get(3, 0)
        rows.append({"id": u.id, "reg_no": u.reg_no, "name": u.name, "email": u.email, "dept": u.dept,
                     "year": u.year, "section": u.section, "easy": easy, "medium": medium, "hard": hard,
                     "total": easy + medium + hard})
    return rows


def rank(rows: list[dict]) -> list[dict]:
    """Sorted best-first and numbered (ties share a rank)."""
    ordered = sorted(rows, key=lambda r: (-r["total"], -r["hard"], -r["medium"], r["name"]))
    previous, position = None, 0
    for index, row in enumerate(ordered):
        score = (row["total"], row["hard"], row["medium"])
        if score != previous:
            previous, position = score, index + 1
        row["rank"] = position
    return ordered


def board(db: Session, query, course_id: int | None = None) -> list[dict]:
    """Every student in the query, with counts, ranked. Optionally scoped to one course's problems."""
    return rank(with_counts(db, list(db.scalars(query.order_by(User.name))), course_id))


def problem_totals(db: Session, course_id: int | None = None) -> dict:
    """Published problems per difficulty for one course (or all)."""
    query = select(Problem.difficulty_id, func.count()).where(Problem.is_published.is_(True)).group_by(Problem.difficulty_id)
    if course_id:
        query = query.where(Problem.course_id == course_id)
    by = dict(db.execute(query).all())
    return {"easy": by.get(1, 0), "medium": by.get(2, 0), "hard": by.get(3, 0), "total": sum(by.values())}


def heatmap(db: Session, user: User) -> dict:
    """Daily submission counts for the last year: {'YYYY-MM-DD': {'total': n, 'accepted': n}}."""
    since = (now() - timedelta(days=364)).replace(hour=0, minute=0, second=0, microsecond=0)
    day = func.date(Submission.created_at)
    query = (select(day, func.count(), func.sum(case((Submission.status == "right", 1), else_=0)))
             .where(Submission.user_id == user.id, Submission.created_at >= since).group_by(day))
    return {str(d): {"total": int(total), "accepted": int(accepted or 0)} for d, total, accepted in db.execute(query)}


def csv_text(header: list, rows, *, guard: bool = True) -> str:
    """CSV with a UTF-8 BOM so Excel opens it cleanly; `guard` defuses spreadsheet formulas."""
    def safe(value):
        if guard and isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
            return "'" + value
        return value

    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(header)
    for row in rows:
        writer.writerow([safe(v) for v in row])
    return "\ufeff" + out.getvalue()


def csv_download(filename: str, text: str) -> Response:
    return Response(text, media_type="text/csv; charset=UTF-8",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})
