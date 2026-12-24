"""Bulk-creates students / faculty from parsed spreadsheet rows. Re-uploading updates existing people."""
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..forms import EMAIL
from ..models import Course, CourseFaculty, User
from ..security import hash_password, temporary_password
from .mail import send_account_created

# column sizes; longer cells are reported instead of failing the whole upload on MySQL
LIMITS = {"reg_no": 32, "faculty_id": 32, "name": 255, "email": 255, "dept": 64, "section": 16, "phone": 20}


def year_number(value: str) -> int | None:
    """"2", "2nd", "II", "Second" -> 2"""
    value = value.strip().lower()
    if match := re.search(r"\d+", value):
        year = int(match.group())
        return year if year <= 10 else None
    return {"i": 1, "ii": 2, "iii": 3, "iv": 4, "first": 1, "second": 2, "third": 3, "fourth": 4}.get(value)


def _nullable(value: str) -> str | None:
    return value.strip() or None


def _resolve(cell: str, lookup: dict) -> tuple[list, list[str]]:
    """Comma separated codes -> (ids, unknown tokens)."""
    found, unknown = [], []
    for token in filter(None, (t.strip() for t in re.split(r"[,;/\n|]+", cell))):
        if token.lower() in lookup:
            if lookup[token.lower()] not in found:
                found.append(lookup[token.lower()])
        else:
            unknown.append(token)
    return found, unknown


def _check(db: Session, row: dict, line: int, role: str, key: str, label: str, errors: list) -> tuple | None:
    """Validate one row; returns (existing user or None, email) if it can be imported."""
    ident, email = row.get(key, ""), row.get("email", "").lower()
    if not ident or not row.get("name") or not EMAIL.match(email):
        errors.append(f"Row {line}: {label}, name and a valid email are required.")
        return None
    if long := [c for c, size in LIMITS.items() if len(row.get(c, "")) > size]:
        errors.append(f"Row {line}: value too long in {', '.join(long)}.")
        return None
    user = (db.scalar(select(User).where(getattr(User, key) == ident))
            or db.scalar(select(User).where(User.email == email)))
    if user and user.role != role:
        errors.append(f"Row {line}: {email} already belongs to a {user.role} account.")
        return None
    other = db.scalar(select(User.id).where(User.email == email))
    if other and (not user or other != user.id):
        errors.append(f"Row {line}: email {email} is used by another account.")
        return None
    return user, email


def _save(db: Session, user: User | None, role: str, values: dict, out: dict) -> tuple[User, str | None]:
    password = None
    if user is None:
        password = temporary_password()
        user = User(password=hash_password(password))
        db.add(user)
        out["created"] += 1
    else:
        out["updated"] += 1
    for name, value in values.items():
        setattr(user, name, value)
    user.set_role(role)
    db.flush()
    return user, password


def _mail(user: User, password: str, line: int, out: dict) -> None:
    if send_account_created(user, password):
        out["mailed"] += 1
    else:
        out["errors"].append(f"Row {line}: account created but the email to {user.email} could not be sent.")


def _course_lookup(db: Session) -> dict:
    return {c.code.lower(): c for c in db.scalars(select(Course))}


def import_students(db: Session, rows: list[dict]) -> dict:
    out = {"created": 0, "updated": 0, "mailed": 0, "errors": []}
    courses = _course_lookup(db)
    faculty = {f.faculty_id.lower(): f for f in db.scalars(select(User).where(User.role == "faculty")) if f.faculty_id}
    if rows and "courses" not in rows[0]:
        out["errors"].append('No "Courses" column was recognised, so nobody was enrolled in a course. '
                             'Name the column "Courses" (course codes separated by commas) and upload again.')

    for line, row in enumerate(rows, start=2):
        checked = _check(db, row, line, "student", "reg_no", "reg no", out["errors"])
        if not checked:
            continue
        user, email = checked
        user, password = _save(db, user, "student", {
            "name": row["name"], "email": email, "reg_no": row["reg_no"],
            "dept": _nullable(row.get("dept", "")), "year": year_number(row.get("year", "")),
            "section": _nullable(row.get("section", "")), "phone": _nullable(row.get("phone", "")),
        }, out)
        if row.get("courses"):
            user.courses, unknown = _resolve(row["courses"], courses)
            if unknown:
                out["errors"].append(f"Row {line}: unknown course code(s): {', '.join(unknown)}")
        if row.get("faculties"):
            user.mapped_faculty, unknown = _resolve(row["faculties"], faculty)
            if unknown:
                out["errors"].append(f"Row {line}: unknown faculty id(s): {', '.join(unknown)} (upload faculty first)")
        db.commit()  # one row per transaction, so a mailed password always belongs to a saved account
        if password:
            _mail(user, password, line, out)
    return out


def import_faculty(db: Session, rows: list[dict]) -> dict:
    """One row per faculty + course (+ dept/year/section); the sheet replaces that faculty's previous assignments."""
    out = {"created": 0, "updated": 0, "mailed": 0, "errors": []}
    courses = _course_lookup(db)
    seen: dict[str, User] = {}
    added: set[tuple] = set()
    to_mail: list[tuple] = []
    if rows and "courses" not in rows[0]:
        out["errors"].append('No "Course Handled" column was recognised, so no courses were assigned. '
                             'Name the column "Course Handled" and upload again.')

    for line, row in enumerate(rows, start=2):
        ident = row.get("faculty_id", "")
        checked = _check(db, row, line, "faculty", "faculty_id", "faculty id", out["errors"])
        if not checked:
            continue
        user, email = checked
        if ident not in seen:
            user, password = _save(db, user, "faculty", {
                "name": row["name"], "email": email, "faculty_id": ident,
                "phone": _nullable(row.get("phone", "")), "dept": _nullable(row.get("dept", "")),
            }, out)
            if password:
                to_mail.append((user, password, line))
            user.assignments.clear()
            db.flush()
            seen[ident] = user

        found, unknown = _resolve(row.get("courses", ""), courses)
        if unknown:
            out["errors"].append(f"Row {line}: unknown course code(s): {', '.join(unknown)}")
        for course in found:
            values = (seen[ident].id, course.id, _nullable(row.get("dept", "")),
                      year_number(row.get("year", "")), _nullable(row.get("section", "")))
            if values not in added:
                added.add(values)
                seen[ident].assignments.append(CourseFaculty(
                    course_id=values[1], dept=values[2], year=values[3], section=values[4]))
        db.flush()

    db.commit()
    for user, password, line in to_mail:  # only after the accounts are really saved
        _mail(user, password, line, out)
    return out
