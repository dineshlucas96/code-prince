"""Student area: home, course page, problem list, editor and progress dashboard."""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import config
from ..db import get_db
from ..deps import accessible_course_ids, can_access_problem, current_user, find, roles
from ..inertia import jsonable, page_number, paginate, redirect, render
from ..models import (Constraint, Course, Difficulty, Example, Hint, Problem, Scaffold, Submission, Testcase, Topic,
                      User, course_user, explored_problems, related_topics)
from ..services import progress

router = APIRouter()


def statuses(db: Session, user: User) -> dict[int, str]:
    rows = db.execute(select(explored_problems.c.problem_id, explored_problems.c.status)
                      .where(explored_problems.c.user_id == user.id))
    return dict(rows.all())


def difficulties(db: Session) -> dict[int, dict]:
    return {d.id: jsonable(d) for d in db.scalars(select(Difficulty).order_by(Difficulty.id))}


def topics_of(db: Session, problem_ids: list[int]) -> dict[int, list[dict]]:
    out: dict[int, list[dict]] = {}
    query = (select(related_topics.c.problem_id, Topic.id, Topic.name)
             .join(Topic, Topic.id == related_topics.c.topic_id)
             .where(related_topics.c.problem_id.in_(problem_ids)))
    for problem_id, topic_id, name in db.execute(query):
        out.setdefault(problem_id, []).append({"id": topic_id, "name": name})
    return out


def courses_by_id(db: Session, ids) -> dict[int, dict]:
    return {c.id: {"id": c.id, "code": c.code, "name": c.name}
            for c in db.scalars(select(Course).where(Course.id.in_(list(ids))))}


@router.get("/dashboard", name="dashboard")
def dashboard(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Role-aware home. Students see their courses with progress."""
    if user.role == "admin":
        return redirect(request, "/admin")
    if user.role == "faculty":
        return redirect(request, "/faculty")

    solved = {pid for pid, status in statuses(db, user).items() if status == "solved"}
    courses = []
    query = select(Course).where(Course.id.in_(accessible_course_ids(db, user))).order_by(Course.code)
    for course in db.scalars(query):
        ids = set(db.scalars(select(Problem.id).where(Problem.course_id == course.id, Problem.is_published.is_(True))))
        courses.append({"id": course.id, "code": course.code, "name": course.name, "description": course.description,
                        "total": len(ids), "solved": len(ids & solved)})

    recent = db.execute(select(Submission, Problem.name).join(Problem, Problem.id == Submission.problem_id)
                        .where(Submission.user_id == user.id)
                        .order_by(Submission.created_at.desc(), Submission.id.desc()).limit(8))
    return render(request, "Dashboard", {"courses": courses, "recent": [
        {"id": s.id, "problem_id": s.problem_id, "language_id": s.language_id, "status": s.status,
         "created_at": s.created_at, "problem": {"id": s.problem_id, "name": name}} for s, name in recent]})


@router.get("/progress", name="progress")
def progress_page(request: Request, user: User = Depends(roles("student")), db: Session = Depends(get_db)):
    """Course-wise progress, daily heat map and a per-course leaderboard with own rank."""
    courses = [{"id": c.id, "code": c.code, "name": c.name} for c in db.scalars(
        select(Course).where(Course.id.in_(accessible_course_ids(db, user))).order_by(Course.code))]

    def counts(row):
        return {k: row[k] for k in progress.LEVELS}

    per_course = [{**c, "solved": counts(progress.with_counts(db, [user], c["id"])[0]),
                   "totals": progress.problem_totals(db, c["id"])} for c in courses]

    wanted = request.query_params.get("course", "")
    selected = next((c for c in courses if str(c["id"]) == wanted), courses[0] if courses else None)
    board = None
    if selected:
        rows = progress.board(db, progress.students().where(progress.enrolled_in(selected["id"])), selected["id"])
        keys = ("id", "name", "dept", "section", "easy", "medium", "hard", "total", "rank")
        me = next((r for r in rows if r["id"] == user.id), None)
        board = {"course": selected, "size": len(rows), "rank": me and me["rank"],
                 "top": [{k: r[k] for k in keys} for r in rows[:10]],
                 "me": me and {k: me[k] for k in keys}}

    return render(request, "Progress", {
        "overall": counts(progress.with_counts(db, [user])[0]), "courses": per_course,
        "heatmap": progress.heatmap(db, user), "board": board, "courseOptions": courses})


@router.get("/courses/{course_id}", name="courses.show")
def course_page(request: Request, course_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    course = find(db, Course, course_id)
    if course.id not in accessible_course_ids(db, user):
        raise HTTPException(403, "You are not enrolled in this course.")

    query = select(Problem).where(Problem.course_id == course.id).order_by(Problem.id)
    if user.role != "admin":
        query = query.where(Problem.is_published.is_(True))
    problems = list(db.scalars(query))
    mine, levels = statuses(db, user), difficulties(db)
    cards = {p.id: {**jsonable(p), "difficulty": levels.get(p.difficulty_id), "status": mine.get(p.id)}
             for p in problems}
    linked = topics_of(db, list(cards))

    topics = [{**jsonable(t), "problems": [cards[p] for p in cards if any(x["id"] == t.id for x in linked.get(p, []))]}
              for t in db.scalars(select(Topic).where(Topic.course_id == course.id).order_by(Topic.name))]
    return render(request, "Course", {
        "course": {"id": course.id, "code": course.code, "name": course.name, "description": course.description},
        "topics": topics, "untopiced": [card for pid, card in cards.items() if pid not in linked]})


@router.get("/problems", name="problems.index")
def problem_set(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    course_ids = accessible_course_ids(db, user)
    params = request.query_params
    filters = {k: params[k] for k in ("course", "difficulty", "topic", "search") if params.get(k)}

    query = select(Problem).where(Problem.course_id.in_(course_ids))
    if user.role != "admin":
        query = query.where(Problem.is_published.is_(True))
    for name, column in (("course", Problem.course_id), ("difficulty", Problem.difficulty_id)):
        if name in filters:
            query = query.where(column == filters[name])
    if "topic" in filters:
        query = query.where(Problem.id.in_(
            select(related_topics.c.problem_id).where(related_topics.c.topic_id == filters["topic"])))
    if "search" in filters:
        query = query.where(Problem.name.contains(filters["search"], autoescape=True))

    page, per_page = page_number(request), 20
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    problems = list(db.scalars(query.order_by(Problem.id).limit(per_page).offset((page - 1) * per_page)))
    ids = [p.id for p in problems]
    mine, levels, linked = statuses(db, user), difficulties(db), topics_of(db, ids)
    owners = courses_by_id(db, {p.course_id for p in problems})
    rows = [{**jsonable(p), "difficulty": levels.get(p.difficulty_id), "course": owners.get(p.course_id),
             "topics": linked.get(p.id, []), "status": mine.get(p.id)} for p in problems]

    courses = []
    for course in db.scalars(select(Course).where(Course.id.in_(course_ids)).order_by(Course.code)):
        courses.append({"id": course.id, "code": course.code, "name": course.name, "topics": [
            jsonable(t) for t in db.scalars(select(Topic).where(Topic.course_id == course.id))]})

    return render(request, "ProblemSet", {
        "problems": paginate(request, rows, total, page, per_page), "courses": courses,
        "difficulties": list(levels.values()), "filters": filters})


@router.get("/problems/{problem_id}", name="problems.show")
def editor(request: Request, problem_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    problem = find(db, Problem, problem_id)
    if not can_access_problem(db, user, problem):
        raise HTTPException(403, "You are not enrolled in this course.")

    def children(model, *order):
        return [jsonable(row) for row in db.scalars(
            select(model).where(model.problem_id == problem.id).order_by(*order, model.id))]

    data = jsonable(problem)
    del data["tc_parameters"]
    data.update(
        difficulty=difficulties(db).get(problem.difficulty_id),
        course=courses_by_id(db, [problem.course_id]).get(problem.course_id),
        topics=topics_of(db, [problem.id]).get(problem.id, []),
        examples=children(Example), constraints=children(Constraint), hints=children(Hint, Hint.hint_number),
        testcases=[{"id": t.id, "problem_id": t.problem_id, "testcase": t.testcase,
                    "expected_output": t.expected_output} for t in db.scalars(
            select(Testcase).where(Testcase.problem_id == problem.id, Testcase.is_trivial.is_(True))
            .order_by(Testcase.id))],
    )
    scaffolds = {s.language_id: s.scaffholding for s in db.scalars(
        select(Scaffold).where(Scaffold.problem_id == problem.id))}
    return render(request, "EditorPage", {
        "problem": data, "scaffolds": scaffolds, "languages": config.LANGUAGES,
        "status": statuses(db, user).get(problem.id)})
