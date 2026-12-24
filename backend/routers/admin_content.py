"""Admin: courses, topics, enrolment, problems and test cases."""
import re
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BeforeValidator, Field
from sqlalchemy import delete, func, insert, or_, select
from sqlalchemy.orm import Session

from .. import config
from ..db import get_db
from ..deps import admin_only, find
from ..forms import EMAIL, Form, FormError, ListOf, Upload, payload, require_upload, validate
from ..inertia import back, jsonable, page_number, paginate, redirect, render
from ..models import (Constraint, Course, Difficulty, Example, Hint, Problem, Scaffold, Submission, Testcase, Topic,
                      User, course_user, explored_problems, related_topics, similar_problems)
from ..services import testcase_csv
from ..services.progress import csv_download

router = APIRouter(prefix="/admin", dependencies=[Depends(admin_only)])


def count(db: Session, model, *where) -> int:
    return db.scalar(select(func.count()).select_from(model).where(*where))


class CourseForm(Form):
    code: str = Field(max_length=32)
    name: str = Field(max_length=127)
    description: str | None = Field(None, max_length=5000)
    is_active: bool = True


class TopicForm(Form):
    name: str = Field(max_length=127)


class ExampleForm(Form):
    input: str = Field(max_length=5000)
    output: str = Field(max_length=5000)
    explaination: str | None = Field(None, max_length=5000)


def _as_map(value):
    return value if isinstance(value, dict) else {}


class ProblemForm(Form):
    course_id: int
    name: str = Field(max_length=127)
    difficulty_id: int
    description: str = Field(max_length=50000)
    is_published: bool = True
    time_limit_ms: int = Field(ge=100, le=15000)
    memory_limit_kb: int = Field(ge=16384, le=1048576)
    topic_ids: Annotated[list[int], ListOf] = []
    examples: Annotated[list[ExampleForm], ListOf] = Field([], max_length=10)
    constraints: Annotated[list[Annotated[str, Field(max_length=255)]], ListOf] = Field([], max_length=20)
    hints: Annotated[list[Annotated[str, Field(max_length=2000)]], ListOf] = Field([], max_length=10)
    scaffolds: Annotated[dict[str, Annotated[str, Field(max_length=20000)] | None], BeforeValidator(_as_map)] = {}


# ---- courses ----------------------------------------------------------------

@router.get("/courses", name="admin.courses.index")
def courses(request: Request, db: Session = Depends(get_db)):
    return render(request, "Admin/Courses/Index", {"courses": [
        {**jsonable(c),
         "students_count": count(db, course_user, course_user.c.course_id == c.id),
         "problems_count": count(db, Problem, Problem.course_id == c.id),
         "topics_count": count(db, Topic, Topic.course_id == c.id)}
        for c in db.scalars(select(Course).order_by(Course.code))]})


def save_course(db: Session, data: dict, course: Course | None) -> Course:
    form = validate(CourseForm, data)
    other = db.scalar(select(Course.id).where(Course.code == form.code))
    if other and (course is None or other != course.id):
        raise FormError({"code": "The code has already been taken."})
    if course is None:
        course = Course()
        db.add(course)
    for name, value in form.model_dump(exclude_unset=True).items():
        setattr(course, name, value)
    db.commit()
    return course


@router.post("/courses", name="admin.courses.store")
def store_course(request: Request, data: dict = Depends(payload), db: Session = Depends(get_db)):
    course = save_course(db, data, None)
    return redirect(request, f"/admin/courses/{course.id}", success="Course created.")


@router.get("/courses/{course_id}", name="admin.courses.show")
def show_course(request: Request, course_id: int, db: Session = Depends(get_db)):
    course = find(db, Course, course_id)
    levels = {d.id: jsonable(d) for d in db.scalars(select(Difficulty))}
    return render(request, "Admin/Courses/Show", {
        "course": course,
        "topics": [{**jsonable(t), "problems_count": count(db, related_topics, related_topics.c.topic_id == t.id)}
                   for t in db.scalars(select(Topic).where(Topic.course_id == course.id).order_by(Topic.name))],
        "problems": [{"id": p.id, "name": p.name, "difficulty_id": p.difficulty_id, "is_published": p.is_published,
                      "course_id": p.course_id, "difficulty": levels.get(p.difficulty_id),
                      "testcases_count": count(db, Testcase, Testcase.problem_id == p.id)}
                     for p in db.scalars(select(Problem).where(Problem.course_id == course.id).order_by(Problem.id))],
        "students": [{"id": s.id, "name": s.name, "email": s.email} for s in db.scalars(
            select(User).join(course_user, course_user.c.user_id == User.id)
            .where(course_user.c.course_id == course.id).order_by(User.name))],
    })


@router.put("/courses/{course_id}", name="admin.courses.update")
@router.patch("/courses/{course_id}", name="admin.courses.patch", include_in_schema=False)
def update_course(request: Request, course_id: int, data: dict = Depends(payload), db: Session = Depends(get_db)):
    save_course(db, data, find(db, Course, course_id))
    return back(request, success="Course updated.")


@router.delete("/courses/{course_id}", name="admin.courses.destroy")
def destroy_course(request: Request, course_id: int, db: Session = Depends(get_db)):
    db.delete(find(db, Course, course_id))
    db.commit()
    return redirect(request, "/admin/courses", success="Course deleted.")


@router.post("/courses/{course_id}/students", name="admin.courses.students.add")
def add_students(request: Request, course_id: int, data: dict = Depends(payload), db: Session = Depends(get_db)):
    """Pasted emails or an uploaded .csv (one email per row, optional "email" header)."""
    course = find(db, Course, course_id)
    raw = str(data.get("emails") or "")
    if len(raw) > 200000:
        raise FormError({"emails": "The emails field is too long."})
    if isinstance(data.get("file"), Upload):
        raw += "\n" + require_upload(data, "file", ("csv", "txt"), 2).content.decode("utf-8", errors="replace")

    emails = list(dict.fromkeys(
        e for part in re.split(r"[\s,;]+", raw.lower()) if EMAIL.match(e := part.strip("\"'\ufeff"))))
    if not emails:
        raise FormError({"emails": "No valid email addresses found."})

    users = list(db.scalars(select(User).where(func.lower(User.email).in_(emails), User.is_admin.is_(False))))
    for user in users:
        if course not in user.courses:
            user.courses.append(course)
    db.commit()

    missing = [e for e in emails if e not in {u.email.lower() for u in users}]
    message = f"{len(users)} student(s) enrolled."
    if missing:
        message += " Not registered yet: " + ", ".join(missing[:10]) + ("…" if len(missing) > 10 else "")
    return back(request, success=message)


@router.delete("/courses/{course_id}/students/{user_id}", name="admin.courses.students.remove")
def remove_student(request: Request, course_id: int, user_id: int, db: Session = Depends(get_db)):
    find(db, Course, course_id)
    db.execute(delete(course_user).where(course_user.c.course_id == course_id, course_user.c.user_id == user_id))
    db.commit()
    return back(request, success="Student removed.")


@router.post("/courses/{course_id}/topics", name="admin.courses.topics.store")
def store_topic(request: Request, course_id: int, data: dict = Depends(payload), db: Session = Depends(get_db)):
    course = find(db, Course, course_id)
    form = validate(TopicForm, data)
    if db.scalar(select(Topic.id).where(Topic.name == form.name)):  # topic names are unique across courses
        raise FormError({"name": "The name has already been taken."})
    db.add(Topic(name=form.name, course_id=course.id))
    db.commit()
    return back(request, success="Topic added.")


@router.delete("/topics/{topic_id}", name="admin.topics.destroy")
def destroy_topic(request: Request, topic_id: int, db: Session = Depends(get_db)):
    topic = find(db, Topic, topic_id)
    db.execute(delete(related_topics).where(related_topics.c.topic_id == topic.id))
    db.delete(topic)
    db.commit()
    return back(request, success="Topic deleted.")


# ---- problems ---------------------------------------------------------------

@router.get("/problems", name="admin.problems.index")
def problems(request: Request, db: Session = Depends(get_db)):
    filters = {k: v for k in ("course", "search") if (v := request.query_params.get(k))}
    query = select(Problem)
    if "course" in filters:
        query = query.where(Problem.course_id == filters["course"])
    if "search" in filters:
        query = query.where(Problem.name.contains(filters["search"], autoescape=True))
    page, per_page = page_number(request), 20
    total = count(db, query.subquery())
    levels = {d.id: jsonable(d) for d in db.scalars(select(Difficulty))}
    owners = {c.id: {"id": c.id, "code": c.code, "name": c.name} for c in db.scalars(select(Course))}
    rows = [{**jsonable(p), "difficulty": levels.get(p.difficulty_id), "course": owners.get(p.course_id),
             "testcases_count": count(db, Testcase, Testcase.problem_id == p.id)}
            for p in db.scalars(query.order_by(Problem.id.desc()).limit(per_page).offset((page - 1) * per_page))]
    return render(request, "Admin/Problems/Index", {
        "problems": paginate(request, rows, total, page, per_page),
        "courses": list(owners.values()), "filters": filters})


def form_props(db: Session) -> dict:
    return {
        "courses": [{"id": c.id, "code": c.code, "name": c.name, "topics": [
            jsonable(t) for t in db.scalars(select(Topic).where(Topic.course_id == c.id))]}
            for c in db.scalars(select(Course).order_by(Course.code))],
        "difficulties": [jsonable(d) for d in db.scalars(select(Difficulty).order_by(Difficulty.id))],
        "languages": config.LANGUAGES,
    }


@router.get("/problems/create", name="admin.problems.create")
def create_problem(request: Request, db: Session = Depends(get_db)):
    course = request.query_params.get("course", "")
    return render(request, "Admin/Problems/Form", {
        **form_props(db), "problem": None, "preselectedCourse": int(course) or None if course.isdigit() else None})


def validated_problem(db: Session, data: dict, problem: Problem | None) -> ProblemForm:
    form = validate(ProblemForm, data)
    errors = {}
    if not db.get(Course, form.course_id):
        errors["course_id"] = "The selected course id is invalid."
    if not db.get(Difficulty, form.difficulty_id):
        errors["difficulty_id"] = "The selected difficulty id is invalid."
    other = db.scalar(select(Problem.id).where(Problem.name == form.name))
    if other and (problem is None or other != problem.id):
        errors["name"] = "The name has already been taken."
    if errors:
        raise FormError(errors)
    return form


CHILDREN = (Example, Constraint, Hint, Scaffold)


def fill_problem(db: Session, problem: Problem, form: ProblemForm) -> None:
    for name in ("course_id", "name", "difficulty_id", "description", "is_published", "time_limit_ms",
                 "memory_limit_kb"):
        setattr(problem, name, getattr(form, name))
    problem.tc_parameters = problem.tc_parameters or ""
    db.add(problem)
    db.flush()

    # Only topics that belong to the chosen course are attached
    topic_ids = db.scalars(select(Topic.id).where(Topic.id.in_(form.topic_ids), Topic.course_id == form.course_id))
    links = [{"problem_id": problem.id, "topic_id": t} for t in topic_ids]
    db.execute(delete(related_topics).where(related_topics.c.problem_id == problem.id))
    if links:
        db.execute(insert(related_topics), links)

    for model in CHILDREN:
        db.execute(delete(model).where(model.problem_id == problem.id))
    db.add_all(Example(problem_id=problem.id, **e.model_dump()) for e in form.examples)
    db.add_all(Constraint(problem_id=problem.id, constraint=c) for c in form.constraints)
    db.add_all(Hint(problem_id=problem.id, hint_number=i, brief=h) for i, h in enumerate(form.hints))
    db.add_all(Scaffold(problem_id=problem.id, language_id=int(lang), scaffholding=code)
               for lang, code in form.scaffolds.items()
               if lang.isdigit() and int(lang) in config.LANGUAGE_IDS and code and code.strip())


def add_cases(db: Session, problem_id: int, rows: list[dict]) -> None:
    if rows:
        db.execute(insert(Testcase), [{"problem_id": problem_id, **row} for row in rows])


@router.post("/problems", name="admin.problems.store")
def store_problem(request: Request, data: dict = Depends(payload), db: Session = Depends(get_db)):
    form = validated_problem(db, data, None)
    # Parse the test cases first so a bad file doesn't leave a half-created problem behind.
    cases: list[dict] = []
    if isinstance(data.get("testcases_file"), Upload):
        file = require_upload(data, "testcases_file", ("csv", "txt"), 10)
        cases, errors = testcase_csv.parse(file.content)
        if errors:
            raise FormError({"testcases_file": errors[0]})
    problem = Problem()
    fill_problem(db, problem, form)
    add_cases(db, problem.id, cases)
    db.commit()
    # Always land on the Tests page: either it confirms the import, or it asks for the upload.
    message = (f"Problem created with {len(cases)} test case(s)." if cases else
               "Problem created. Students cannot be judged until you upload its test cases below.")
    return redirect(request, f"/admin/problems/{problem.id}/testcases", success=message)


@router.get("/problems/{problem_id}/edit", name="admin.problems.edit")
def edit_problem(request: Request, problem_id: int, db: Session = Depends(get_db)):
    p = find(db, Problem, problem_id)

    def children(model, *order):
        return list(db.scalars(select(model).where(model.problem_id == p.id).order_by(*order, model.id)))

    return render(request, "Admin/Problems/Form", {
        **form_props(db), "preselectedCourse": None,
        "problem": {
            "id": p.id, "course_id": p.course_id, "name": p.name, "difficulty_id": p.difficulty_id,
            "description": p.description, "is_published": p.is_published, "time_limit_ms": p.time_limit_ms,
            "memory_limit_kb": p.memory_limit_kb,
            "topic_ids": list(db.scalars(select(related_topics.c.topic_id).where(related_topics.c.problem_id == p.id))),
            "examples": [{"input": e.input, "output": e.output, "explaination": e.explaination or ""}
                         for e in children(Example)],
            "constraints": [c.constraint for c in children(Constraint)],
            "hints": [h.brief for h in children(Hint, Hint.hint_number)],
            "scaffolds": {s.language_id: s.scaffholding for s in children(Scaffold)},
            "testcase_total": count(db, Testcase, Testcase.problem_id == p.id),
            "testcase_samples": count(db, Testcase, Testcase.problem_id == p.id, Testcase.is_trivial.is_(True)),
        },
    })


@router.put("/problems/{problem_id}", name="admin.problems.update")
@router.patch("/problems/{problem_id}", name="admin.problems.patch", include_in_schema=False)
def update_problem(request: Request, problem_id: int, data: dict = Depends(payload), db: Session = Depends(get_db)):
    problem = find(db, Problem, problem_id)
    fill_problem(db, problem, validated_problem(db, data, problem))
    db.commit()
    return back(request, success="Problem saved.")


@router.delete("/problems/{problem_id}", name="admin.problems.destroy")
def destroy_problem(request: Request, problem_id: int, db: Session = Depends(get_db)):
    problem = find(db, Problem, problem_id)
    for model in (*CHILDREN, Testcase, Submission):
        db.execute(delete(model).where(model.problem_id == problem.id))
    db.execute(delete(related_topics).where(related_topics.c.problem_id == problem.id))
    db.execute(delete(similar_problems).where(or_(similar_problems.c.problem1_id == problem.id,
                                                  similar_problems.c.problem2_id == problem.id)))
    db.execute(delete(explored_problems).where(explored_problems.c.problem_id == problem.id))
    db.delete(problem)
    db.commit()
    return redirect(request, "/admin/problems", success="Problem deleted.")


# ---- test cases -------------------------------------------------------------

@router.get("/testcases/template", name="admin.testcases.template")
def testcases_template():
    return csv_download("testcases-template.csv", testcase_csv.template())


@router.get("/problems/{problem_id}/testcases", name="admin.problems.testcases")
def testcases(request: Request, problem_id: int, db: Session = Depends(get_db)):
    problem = find(db, Problem, problem_id)
    page, per_page = page_number(request), 25
    total = count(db, Testcase, Testcase.problem_id == problem.id)
    rows = [jsonable(t) for t in db.scalars(
        select(Testcase).where(Testcase.problem_id == problem.id).order_by(Testcase.id)
        .limit(per_page).offset((page - 1) * per_page))]
    return render(request, "Admin/Problems/Testcases", {
        "problem": {"id": problem.id, "name": problem.name},
        "testcases": paginate(request, rows, total, page, per_page),
        "totals": {"all": total, "samples": count(db, Testcase, Testcase.problem_id == problem.id,
                                                  Testcase.is_trivial.is_(True))}})


@router.post("/problems/{problem_id}/testcases", name="admin.problems.testcases.import")
def import_testcases(request: Request, problem_id: int, data: dict = Depends(payload), db: Session = Depends(get_db)):
    problem = find(db, Problem, problem_id)
    file = require_upload(data, "file", ("csv", "txt"), 10)
    if data.get("mode") not in ("replace", "append"):
        raise FormError({"mode": "The selected mode is invalid."})
    rows, errors = testcase_csv.parse(file.content)
    if errors:
        raise FormError({"file": errors[0]})
    if data["mode"] == "replace":
        db.execute(delete(Testcase).where(Testcase.problem_id == problem.id))
    add_cases(db, problem.id, rows)
    db.commit()
    return back(request, success=f"{len(rows)} test case(s) imported.")


@router.get("/problems/{problem_id}/testcases.csv", name="admin.problems.testcases.export")
def export_testcases(problem_id: int, db: Session = Depends(get_db)):
    problem = find(db, Problem, problem_id)
    rows = db.scalars(select(Testcase).where(Testcase.problem_id == problem.id).order_by(Testcase.id))
    return csv_download(f"testcases-problem-{problem.id}.csv", testcase_csv.export(rows))


@router.delete("/problems/{problem_id}/testcases/{testcase_id}", name="admin.problems.testcases.destroy")
def destroy_testcase(request: Request, problem_id: int, testcase_id: int, db: Session = Depends(get_db)):
    find(db, Problem, problem_id)
    db.execute(delete(Testcase).where(Testcase.id == testcase_id, Testcase.problem_id == problem_id))
    db.commit()
    return back(request, success="Test case deleted.")
