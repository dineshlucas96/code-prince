import io
import os
import tempfile
import zipfile
from xml.sax.saxutils import escape

_db = os.path.join(tempfile.mkdtemp(), "test.sqlite")
os.environ.update(APP_ENV="testing", APP_KEY="test-key", APP_URL="http://testserver", DATABASE_URL=f"sqlite:///{_db}",
                  QUEUE_CONNECTION="sync", CACHE_DRIVER="memory", MAIL_MAILER="memory", JUDGE0_URL="http://judge.test",
                  VITE_DEV_SERVER="", JUDGE_QUEUE_RUN="run", JUDGE_QUEUE_SUBMIT="submit")

import pytest
from fastapi.testclient import TestClient

from backend.cache import cache
from backend.db import Base, SessionLocal, engine
from backend.main import app
from backend.models import Course, CourseFaculty, Problem, Testcase, User, explored_problems
from backend.security import hash_password
from backend.seed import seed_difficulties
from backend.services import judge, mail

PASSWORD_HASH = hash_password("password")


class Browser:
    """A cookie-keeping client that sends the CSRF header the way Axios does."""

    def __init__(self):
        self.client = TestClient(app, follow_redirects=False)

    def request(self, method, url, *, json_api=False, inertia=False, **kwargs):
        if "XSRF-TOKEN" not in self.client.cookies:
            self.client.get("/login")
        headers = {"X-XSRF-TOKEN": self.client.cookies["XSRF-TOKEN"], **kwargs.pop("headers", {})}
        if json_api:
            headers["Accept"] = "application/json"
        if inertia:
            headers["X-Inertia"] = "true"
        return self.client.request(method, url, headers=headers, **kwargs)

    def get(self, url, **kw):
        return self.request("GET", url, **kw)

    def post(self, url, data=None, **kw):
        return self.request("POST", url, json=data, **kw) if "files" not in kw else self.request("POST", url, data=data, **kw)

    def put(self, url, data=None, **kw):
        return self.request("PUT", url, json=data, **kw)

    def patch(self, url, data=None, **kw):
        return self.request("PATCH", url, json=data, **kw)

    def delete(self, url, data=None, **kw):
        return self.request("DELETE", url, json=data, **kw)

    def login(self, user, password="password"):
        response = self.post("/login", {"email": user.email, "password": password})
        assert response.status_code == 303, response.text
        return self

    def page(self, url):
        """The Inertia page object for a GET."""
        response = self.get(url, inertia=True)
        assert response.status_code == 200, response.text
        return response.json()

    def flash(self):
        """Flash data and errors left by the last form submission."""
        return self.page("/")["props"]


@pytest.fixture(autouse=True)
def fresh():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as session:
        seed_difficulties(session)
    cache.clear()
    mail.outbox.clear()
    judge.transport = None
    yield


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def browser():
    return Browser


class Make:
    def __init__(self, db):
        self.db = db
        self.n = 0

    def save(self, row):
        self.db.add(row)
        self.db.commit()
        return row

    def user(self, role="student", **extra):
        self.n += 1
        values = {"name": f"User {self.n}", "email": f"user{self.n}@example.com", "password": PASSWORD_HASH, **extra}
        user = User(**values)
        user.set_role(role)
        return self.save(user)

    def course(self, code="CS1", students=(), **extra):
        course = Course(code=code, name=extra.pop("name", code), **extra)
        course.students.extend(students)
        return self.save(course)

    def problem(self, course, difficulty=1, published=True):
        self.n += 1
        return self.save(Problem(name=f"P{self.n}", description="d", course_id=course.id, difficulty_id=difficulty,
                                 is_published=published))

    def case(self, problem, stdin="3", out="6", sample=True):
        return self.save(Testcase(problem_id=problem.id, testcase=stdin, expected_output=out, is_trivial=sample))

    def solve(self, user, problem):
        self.db.execute(explored_problems.insert().values(user_id=user.id, problem_id=problem.id, status="solved"))
        self.db.commit()

    def assign(self, faculty, course, **where):
        return self.save(CourseFaculty(user_id=faculty.id, course_id=course.id, **where))


@pytest.fixture
def make(db):
    return Make(db)


def xlsx(rows) -> bytes:
    """A minimal real .xlsx (shared strings + one sheet)."""
    strings, sheet = [], ""
    for r, row in enumerate(rows, start=1):
        sheet += f'<row r="{r}">'
        for c, value in enumerate(row):
            ref = f"{chr(65 + c)}{r}"
            if isinstance(value, int):
                sheet += f'<c r="{ref}"><v>{value}</v></c>'
            else:
                strings.append(value)
                sheet += f'<c r="{ref}" t="s"><v>{len(strings) - 1}</v></c>'
        sheet += "</row>"
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as book:
        book.writestr("xl/sharedStrings.xml",
                      f"<sst {ns}>" + "".join(f"<si><t>{escape(s)}</t></si>" for s in strings) + "</sst>")
        book.writestr("xl/worksheets/sheet1.xml", f"<worksheet {ns}><sheetData>{sheet}</sheetData></worksheet>")
    return out.getvalue()
