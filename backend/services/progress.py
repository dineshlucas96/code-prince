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


STUCK_AFTER = 3          # failed submissions to one problem without solving it
STUCK_WITHIN_DAYS = 14   # older struggles are history, not something to act on today
FAILED = ("wrong", "error", "tle", "mle")


def class_activity(db: Session, course_id: int, students: list[dict]) -> dict:
    """What a class has been doing in one course: a state per student, who is stuck, and how each problem is going."""
    ids = [s["id"] for s in students]
    problems = {p.id: p for p in db.scalars(select(Problem).where(
        Problem.course_id == course_id, Problem.is_published.is_(True)).order_by(Problem.id))}
    week_ago, recent = now() - timedelta(days=7), now() - timedelta(days=STUCK_WITHIN_DAYS)

    explored = db.execute(select(explored_problems.c.user_id, explored_problems.c.problem_id, explored_problems.c.status)
                          .where(explored_problems.c.user_id.in_(ids), explored_problems.c.problem_id.in_(list(problems)))).all()
    solved = {(u, p) for u, p, status in explored if status == "solved"}

    # A failure without a runtime is a judge outage, not the student's attempt.
    failed = case((and_(Submission.status.in_(FAILED), Submission.runtime_ms.is_not(None)), 1), else_=0)
    tries = db.execute(select(Submission.user_id, Submission.problem_id, func.count(), func.sum(failed),
                              func.max(Submission.created_at))
                       .where(Submission.user_id.in_(ids), Submission.problem_id.in_(list(problems)))
                       .group_by(Submission.user_id, Submission.problem_id)).all()

    last, stuck = {}, {}
    tried_by = {(u, p) for u, p, _ in explored}
    for user_id, problem_id, _, fails, at in tries:
        tried_by.add((user_id, problem_id))
        last[user_id] = max(last.get(user_id, at), at)
        if (user_id, problem_id) not in solved and fails >= STUCK_AFTER and at >= recent:
            if user_id not in stuck or fails > stuck[user_id]["fails"]:
                stuck[user_id] = {"problem_id": problem_id, "problem": problems[problem_id].name, "fails": int(fails), "at": at}

    started = {u for u, _ in tried_by}
    people = []
    for s in students:
        at = last.get(s["id"])
        state = ("stuck" if s["id"] in stuck else "active" if at and at >= week_ago
                 else "quiet" if s["id"] in started else "new")
        people.append({"id": s["id"], "name": s["name"], "reg_no": s["reg_no"], "solved": s["total"], "state": state, "last": at})

    names = {s["id"]: s["name"] for s in students}
    return {
        "people": sorted(people, key=lambda p: p["reg_no"] or ""),
        "counts": {state: sum(p["state"] == state for p in people) for state in ("active", "stuck", "quiet", "new")},
        "worked": sum(1 for at in last.values() if at >= week_ago),
        "stuck": [{"id": u, "name": names[u], **stuck[u]} for u in sorted(stuck, key=lambda u: (-stuck[u]["fails"], names[u]))],
        "problems": [{"id": p.id, "name": p.name, "difficulty_id": p.difficulty_id,
                      "tried": sum(pid == p.id for _, pid in tried_by), "solved": sum(pid == p.id for _, pid in solved)}
                     for p in problems.values()],
    }


def solved_by_class(db: Session, problem_ids: list[int]) -> dict[int, int]:
    """How many students have solved each problem."""
    return dict(db.execute(select(explored_problems.c.problem_id, func.count())
                           .join(User, User.id == explored_problems.c.user_id)
                           .where(explored_problems.c.problem_id.in_(problem_ids), explored_problems.c.status == "solved",
                                  User.role == "student").group_by(explored_problems.c.problem_id)).all())


def heatmap(db: Session, user: User, days: int = 364) -> dict:
    """Daily submission counts, for the last year unless told otherwise: {'YYYY-MM-DD': {'total': n, 'accepted': n}}."""
    since = (now() - timedelta(days=days)).replace(hour=0, minute=0, second=0, microsecond=0)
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
