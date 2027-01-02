"""Faculty area (admins may also open these pages)."""
import re

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db, now
from ..deps import accessible_course_ids, find, roles
from ..inertia import page_number, paginate, render
from ..models import Course, CourseFaculty, User
from ..services import progress

router = APIRouter(prefix="/faculty")
staff = roles("faculty", "admin")


@router.get("", name="faculty.home")
def home(request: Request, user: User = Depends(staff), db: Session = Depends(get_db)):
    """Courses mapped to this faculty member."""
    courses = []
    assignments = list(db.scalars(select(CourseFaculty).where(CourseFaculty.user_id == user.id)))
    query = select(Course).where(Course.id.in_(accessible_course_ids(db, user))).order_by(Course.code)
    for course in db.scalars(query):
        mine = progress.students_of_faculty(db, user, course.id).where(progress.enrolled_in(course.id))
        classes = []
        for a in assignments:
            if a.course_id == course.id:
                parts = [a.dept, f"Yr {a.year}" if a.year else None, f"Sec {a.section}" if a.section else None]
                classes.append(" ".join(filter(None, parts)) or "All students")
        rows = progress.with_counts(db, list(db.scalars(mine)), course.id)
        activity = progress.class_activity(db, course.id, rows)
        courses.append({
            "id": course.id, "code": course.code, "name": course.name, "classes": classes,
            "students": len(rows), "problems": len(activity["problems"]), "worked": activity["worked"],
            "counts": activity["counts"], "people": activity["people"], "stuck": activity["stuck"],
        })
    return render(request, "Faculty/Home", {"courses": courses})


def _rows(request: Request, db: Session, user: User, course: Course):
    if user.role != "admin" and course.id not in accessible_course_ids(db, user):
        raise HTTPException(403, "This course is not mapped to you.")
    base = progress.students() if user.role == "admin" else progress.students_of_faculty(db, user, course.id)
    base = base.where(progress.enrolled_in(course.id))
    filters = {k: v for k in ("year", "dept", "section", "search") if (v := request.query_params.get(k))}
    return progress.board(db, progress.apply_filters(base, filters), course.id), base, filters


@router.get("/courses/{course_id}", name="faculty.course")
def course_dashboard(request: Request, course_id: int, user: User = Depends(staff), db: Session = Depends(get_db)):
    course = find(db, Course, course_id)
    rows, base, filters = _rows(request, db, user, course)
    # Searching narrows the table only; the class picture stays whole.
    whole = rows
    if "search" in filters:
        scope = {k: v for k, v in filters.items() if k != "search"}
        whole = progress.board(db, progress.apply_filters(base, scope), course.id)
    page, per_page = page_number(request), 25
    return render(request, "Faculty/Course", {
        "course": {"id": course.id, "code": course.code, "name": course.name},
        "students": paginate(request, rows[(page - 1) * per_page:page * per_page], len(rows), page, per_page),
        "activity": progress.class_activity(db, course.id, whole),
        "filters": filters, "options": progress.filter_options(db, base),
    })


def _natural(value: str | None):
    return [(0, int(p), "") if p.isdigit() else (1, 0, p) for p in re.split(r"(\d+)", value or "")]


@router.get("/courses/{course_id}/report", name="faculty.report")
def report(request: Request, course_id: int, user: User = Depends(staff), db: Session = Depends(get_db)):
    """Reg no, name, solved easy/medium/hard, total (CSV that opens in Excel)."""
    course = find(db, Course, course_id)
    rows, _, _ = _rows(request, db, user, course)
    keys = ("reg_no", "name", "dept", "year", "section", "easy", "medium", "hard", "total")
    text = progress.csv_text(
        ["Reg No", "Student Name", "Dept", "Year", "Section", "Easy", "Medium", "Hard", "Total Solved"],
        [[r[k] for k in keys] for r in sorted(rows, key=lambda r: _natural(r["reg_no"]))])
    code = re.sub(r"[^A-Za-z0-9_-]", "", course.code)
    return progress.csv_download(f"report-{code}-{now():%Y%m%d}.csv", text)
