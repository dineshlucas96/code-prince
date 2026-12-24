"""Admin: overview, students, faculty and password resets."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import Field
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import admin_only, find
from ..forms import Email, Form, FormError, ListOf, payload, require_upload, validate
from ..inertia import back, jsonable, page_number, paginate, render
from ..models import Course, CourseFaculty, Problem, Submission, User, explored_problems
from ..security import hash_password, temporary_password
from ..services import progress, roster, spreadsheet
from ..services.mail import send_account_created

router = APIRouter(prefix="/admin", dependencies=[Depends(admin_only)])


class PersonForm(Form):
    name: str = Field(max_length=255)
    email: Email = Field(max_length=255)
    dept: str | None = Field(None, max_length=64)
    phone: str | None = Field(None, max_length=20)


class StudentForm(PersonForm):
    reg_no: str = Field(max_length=32)
    year: int | None = Field(None, ge=1, le=10)
    section: str | None = Field(None, max_length=16)
    course_ids: Annotated[list[int], ListOf] = []
    faculty_ids: Annotated[list[int], ListOf] = []


class AssignmentForm(Form):
    course_id: int
    dept: str | None = Field(None, max_length=64)
    year: int | None = Field(None, ge=1, le=10)
    section: str | None = Field(None, max_length=16)


class FacultyForm(PersonForm):
    faculty_id: str = Field(max_length=32)
    assignments: Annotated[list[AssignmentForm], ListOf] = Field([], max_length=50)


def person(db: Session, ident: int, role: str) -> User:
    """Admin accounts (and the other role) can't be edited through these routes."""
    user = find(db, User, ident)
    if user.role != role:
        raise HTTPException(404, "Not found.")
    return user


def check_unique(db: Session, errors: dict, column, value, field: str, ignore: int | None) -> None:
    query = select(User.id).where(column == value)
    if ignore:
        query = query.where(User.id != ignore)
    if db.scalar(query.limit(1)):
        errors[field] = f"The {field.replace('_', ' ')} has already been taken."


def rows_by_ids(db: Session, model, ids: list[int], field: str, *where) -> list:
    found = list(db.scalars(select(model).where(model.id.in_(ids), *where)))
    if len(found) != len(set(ids)):
        raise FormError({field: f"The selected {field.replace('_', ' ')} is invalid."})
    return found


@router.get("", name="admin.dashboard")
def dashboard(request: Request, db: Session = Depends(get_db)):
    def count(model, *where):
        return db.scalar(select(func.count()).select_from(model).where(*where))

    course_progress = []
    for course in db.scalars(select(Course).order_by(Course.code)):
        enrolled = list(db.scalars(select(User).where(progress.enrolled_in(course.id))))
        rows = progress.with_counts(db, enrolled, course.id)
        course_progress.append({
            "id": course.id, "code": course.code, "name": course.name, "students": len(enrolled),
            "active": sum(r["total"] > 0 for r in rows),
            "avg": round(sum(r["total"] for r in rows) / len(rows), 1) if rows else 0,
            "problems": progress.problem_totals(db, course.id)["total"]})

    recent = db.execute(select(Submission, User.name, Problem.name)
                        .join(User, User.id == Submission.user_id).join(Problem, Problem.id == Submission.problem_id)
                        .order_by(Submission.created_at.desc(), Submission.id.desc()).limit(10))
    return render(request, "Admin/Dashboard", {
        "stats": {
            "courses": count(Course), "problems": count(Problem),
            "students": count(User, User.role == "student"), "faculty": count(User, User.role == "faculty"),
            "submissions": count(Submission),
            "pending": count(Submission, Submission.status.in_(("processing", "queued")))},
        "leaders": progress.board(db, progress.students())[:10],
        "courseProgress": course_progress,
        "recent": [{"id": s.id, "user_id": s.user_id, "problem_id": s.problem_id, "status": s.status,
                    "created_at": s.created_at, "user": {"id": s.user_id, "name": who},
                    "problem": {"id": s.problem_id, "name": what}} for s, who, what in recent],
    })


# ---- students ---------------------------------------------------------------

@router.get("/students", name="admin.students.index")
def students(request: Request, db: Session = Depends(get_db)):
    params = request.query_params
    filters = {k: v for k in ("year", "dept", "section", "faculty", "course", "search") if (v := params.get(k))}
    course_id = int(filters["course"]) if filters.get("course", "").isdigit() else None

    faculty = None
    if "faculty" in filters:
        faculty = db.scalar(select(User).where(User.role == "faculty", User.faculty_id == filters["faculty"]))
    query = progress.students_of_faculty(db, faculty, course_id) if faculty else progress.students()
    if course_id and not faculty:
        query = query.where(progress.enrolled_in(course_id))
    rows = progress.board(db, progress.apply_filters(query, filters), course_id)

    page, per_page = page_number(request), 25
    return render(request, "Admin/Students/Index", {
        "students": paginate(request, rows[(page - 1) * per_page:page * per_page], len(rows), page, per_page),
        "summary": {"count": len(rows), "solved": sum(r["total"] for r in rows),
                    "active": sum(r["total"] > 0 for r in rows)},
        "filters": filters,
        "options": {
            **progress.filter_options(db, progress.students()),
            "courses": [{"id": c.id, "code": c.code, "name": c.name}
                        for c in db.scalars(select(Course).order_by(Course.code))],
            "faculty": [{"id": f.id, "faculty_id": f.faculty_id, "name": f.name}
                        for f in db.scalars(select(User).where(User.role == "faculty").order_by(User.name))],
        },
        "unknownFaculty": "faculty" in filters and faculty is None,
    })


def import_sheet(request: Request, data: dict, db: Session, importer, noun: str):
    file = require_upload(data, "file", ("xlsx", "csv", "txt"), 5)
    try:
        rows = spreadsheet.read(file.content, file.extension)
    except Exception as exc:
        raise FormError({"file": str(exc)})
    if not rows:
        raise FormError({"file": "The sheet is empty. Row 1 must be the column headings."})
    result = importer(db, rows)
    return back(request, success=(f"{result['created']} {noun} created, {result['updated']} updated. "
                                  f"{result['mailed']} login email(s) sent."),
                import_errors=result["errors"][:50])


@router.post("/students/import", name="admin.students.import")
def import_students(request: Request, data: dict = Depends(payload), db: Session = Depends(get_db)):
    return import_sheet(request, data, db, roster.import_students, "student(s)")


@router.get("/students/template", name="admin.students.template")
def students_template():
    return progress.csv_download("students-template.csv", progress.csv_text(
        ["Reg No", "Name", "Year", "Dept", "Section", "Gmail Id", "Phone No", "Courses (codes)", "Faculty Ids"],
        [["21CS001", "Asha Kumar", "2", "CSE", "A", "asha@gmail.com", "9876543210", "CS101,CS102", "F001"]]))


@router.get("/students/{user_id}", name="admin.students.show")
def student(user_id: int, db: Session = Depends(get_db)):
    """JSON for the edit dialog."""
    user = person(db, user_id, "student")
    keys = ("id", "reg_no", "name", "email", "dept", "year", "section", "phone")
    return {**{k: getattr(user, k) for k in keys},
            "course_ids": [c.id for c in user.courses], "faculty_ids": [f.id for f in user.mapped_faculty]}


def save_student(db: Session, data: dict, user: User | None) -> tuple[User, str | None]:
    form = validate(StudentForm, data)
    errors: dict[str, str] = {}
    check_unique(db, errors, User.reg_no, form.reg_no, "reg_no", user and user.id)
    check_unique(db, errors, User.email, form.email, "email", user and user.id)
    if errors:
        raise FormError(errors)
    courses = rows_by_ids(db, Course, form.course_ids, "course_ids")
    faculty = rows_by_ids(db, User, form.faculty_ids, "faculty_ids", User.role == "faculty")

    password = None
    if user is None:
        password = temporary_password()
        user = User(password=hash_password(password))
        db.add(user)
    for name, value in form.model_dump(exclude_unset=True, exclude={"course_ids", "faculty_ids"}).items():
        setattr(user, name, value)
    user.set_role("student")
    user.courses = courses
    user.mapped_faculty = faculty
    db.commit()
    return user, password


def created_response(request: Request, user: User, password: str, noun: str):
    if send_account_created(user, password):
        return back(request, success=f"{noun} created. Login details were emailed to {user.email}.")
    return back(request, error=f'{noun} created, but the email to {user.email} could not be sent. '
                               'Use "Reset password" to try again.')


@router.post("/students", name="admin.students.store")
def store_student(request: Request, data: dict = Depends(payload), db: Session = Depends(get_db)):
    user, password = save_student(db, data, None)
    return created_response(request, user, password, "Student")


@router.put("/students/{user_id}", name="admin.students.update")
def update_student(request: Request, user_id: int, data: dict = Depends(payload), db: Session = Depends(get_db)):
    save_student(db, data, person(db, user_id, "student"))
    return back(request, success="Student updated.")


@router.delete("/students/{user_id}", name="admin.students.destroy")
def destroy_student(request: Request, user_id: int, db: Session = Depends(get_db)):
    user = person(db, user_id, "student")
    db.execute(delete(Submission).where(Submission.user_id == user.id))
    db.execute(delete(explored_problems).where(explored_problems.c.user_id == user.id))
    db.delete(user)  # course / faculty links cascade
    db.commit()
    return back(request, success="Student deleted.")


@router.post("/accounts/{user_id}/reset-password", name="admin.accounts.reset")
def reset_password(request: Request, user_id: int, db: Session = Depends(get_db)):
    """New temporary password, emailed to the student / faculty member."""
    user = find(db, User, user_id)
    if user.role not in ("student", "faculty"):
        raise HTTPException(404, "Not found.")
    password = temporary_password()
    user.password = hash_password(password)
    db.commit()
    if send_account_created(user, password):
        return back(request, success=f"A new temporary password was emailed to {user.email}.")
    return back(request, error=f"The password was reset, but the email to {user.email} could not be sent.")


# ---- faculty ----------------------------------------------------------------

@router.get("/faculty", name="admin.faculty.index")
def faculty_index(request: Request, db: Session = Depends(get_db)):
    query = select(User).where(User.role == "faculty")
    search = request.query_params.get("search")
    if search:
        query = query.where(or_(*(c.contains(search, autoescape=True)
                                  for c in (User.name, User.faculty_id, User.email))))
    page, per_page = page_number(request), 25
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = []
    for f in db.scalars(query.order_by(User.name).limit(per_page).offset((page - 1) * per_page)):
        mine = progress.students_of_faculty(db, f)
        rows.append({
            "id": f.id, "faculty_id": f.faculty_id, "name": f.name, "email": f.email, "phone": f.phone,
            "students": db.scalar(select(func.count()).select_from(mine.subquery())),
            "assignments": [{"course": a.course and a.course.code, "dept": a.dept, "year": a.year,
                             "section": a.section} for a in f.assignments]})
    return render(request, "Admin/Faculty/Index", {
        "faculty": paginate(request, rows, total, page, per_page),
        "filters": {"search": search} if search else {},
        "courses": [{"id": c.id, "code": c.code, "name": c.name}
                    for c in db.scalars(select(Course).order_by(Course.code))]})


@router.post("/faculty/import", name="admin.faculty.import")
def import_faculty(request: Request, data: dict = Depends(payload), db: Session = Depends(get_db)):
    return import_sheet(request, data, db, roster.import_faculty, "faculty")


@router.get("/faculty/template", name="admin.faculty.template")
def faculty_template():
    return progress.csv_download("faculty-template.csv", progress.csv_text(
        ["Faculty Id", "Name", "Gmail Id", "Mobile No", "Course Handled (code)", "Dept", "Year", "Section"],
        [["F001", "Dr. Ravi", "ravi@gmail.com", "9876500000", "CS101", "CSE", "2", "A"],
         ["F001", "Dr. Ravi", "ravi@gmail.com", "9876500000", "CS101", "CSE", "2", "B"]]))


@router.get("/faculty/{user_id}", name="admin.faculty.show")
def faculty_member(user_id: int, db: Session = Depends(get_db)):
    user = person(db, user_id, "faculty")
    keys = ("id", "faculty_id", "name", "email", "phone", "dept")
    return {**{k: getattr(user, k) for k in keys}, "assignments": [
        {k: getattr(a, k) for k in ("course_id", "dept", "year", "section")} for a in user.assignments]}


def save_faculty(db: Session, data: dict, user: User | None) -> tuple[User, str | None]:
    form = validate(FacultyForm, data)
    errors: dict[str, str] = {}
    check_unique(db, errors, User.faculty_id, form.faculty_id, "faculty_id", user and user.id)
    check_unique(db, errors, User.email, form.email, "email", user and user.id)
    if errors:
        raise FormError(errors)
    rows_by_ids(db, Course, [a.course_id for a in form.assignments], "assignments")

    password = None
    if user is None:
        password = temporary_password()
        user = User(password=hash_password(password))
        db.add(user)
    for name, value in form.model_dump(exclude_unset=True, exclude={"assignments"}).items():
        setattr(user, name, value)
    user.set_role("faculty")
    user.assignments = [CourseFaculty(**a.model_dump()) for a in form.assignments]
    db.commit()
    return user, password


@router.post("/faculty", name="admin.faculty.store")
def store_faculty(request: Request, data: dict = Depends(payload), db: Session = Depends(get_db)):
    user, password = save_faculty(db, data, None)
    return created_response(request, user, password, "Faculty")


@router.put("/faculty/{user_id}", name="admin.faculty.update")
def update_faculty(request: Request, user_id: int, data: dict = Depends(payload), db: Session = Depends(get_db)):
    save_faculty(db, data, person(db, user_id, "faculty"))
    return back(request, success="Faculty updated.")


@router.delete("/faculty/{user_id}", name="admin.faculty.destroy")
def destroy_faculty(request: Request, user_id: int, db: Session = Depends(get_db)):
    db.delete(person(db, user_id, "faculty"))  # assignments and student mappings cascade
    db.commit()
    return back(request, success="Faculty account removed.")
