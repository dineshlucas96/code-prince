"""Tables. Names and columns match the previous Laravel schema, so an existing database keeps working."""
from datetime import datetime

from sqlalchemy import (Boolean, Column, DateTime, ForeignKey, Index, Integer, SmallInteger, String, Table, Text,
                        UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base, now

# MySQL ids are BIGINT UNSIGNED in existing databases; plain Integer keeps new installs and SQLite simple.


def pk() -> Mapped[int]:
    return mapped_column(Integer, primary_key=True)


def fk(target: str, **kw) -> Mapped[int]:
    return mapped_column(ForeignKey(target, **kw), index=True)


class Timestamps:
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=now)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=now, onupdate=now)


course_user = Table(
    "course_user", Base.metadata,
    Column("course_id", ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True),
    Column("user_id", ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("created_at", DateTime, default=now),
    Column("updated_at", DateTime, default=now),
)

faculty_student = Table(
    "faculty_student", Base.metadata,
    Column("faculty_id", ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("student_id", ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
)

related_topics = Table(
    "related_topics", Base.metadata,
    Column("problem_id", Integer, nullable=False),
    Column("topic_id", Integer, nullable=False),
)

similar_problems = Table(
    "similar_problems", Base.metadata,
    Column("problem1_id", Integer, nullable=False),
    Column("problem2_id", Integer, nullable=False),
)

explored_problems = Table(
    "explored_problems", Base.metadata,
    Column("user_id", Integer, nullable=False),
    Column("problem_id", Integer, nullable=False),
    Column("status", String(63), nullable=False),  # solved | attempted
    Column("created_at", DateTime),
    Column("updated_at", DateTime),
    UniqueConstraint("user_id", "problem_id", name="explored_problems_user_problem_unique"),
    Index("explored_problems_problem_status_index", "problem_id", "status"),
)

password_reset_tokens = Table(
    "password_reset_tokens", Base.metadata,
    Column("email", String(255), primary_key=True),
    Column("token", String(255), nullable=False),
    Column("created_at", DateTime),
)


class User(Timestamps, Base):
    __tablename__ = "users"
    id: Mapped[int] = pk()
    name: Mapped[str] = mapped_column(String(255))
    email: Mapped[str] = mapped_column(String(255), unique=True)
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime)
    password: Mapped[str] = mapped_column(String(255))
    remember_token: Mapped[str | None] = mapped_column(String(100))
    avatar_image: Mapped[str | None] = mapped_column(String(255))
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    role: Mapped[str] = mapped_column(String(16), default="student", index=True)  # admin | faculty | student
    reg_no: Mapped[str | None] = mapped_column(String(32), unique=True)
    faculty_id: Mapped[str | None] = mapped_column(String(32), unique=True)
    dept: Mapped[str | None] = mapped_column(String(64), index=True)
    year: Mapped[int | None] = mapped_column(SmallInteger)
    section: Mapped[str | None] = mapped_column(String(16))
    phone: Mapped[str | None] = mapped_column(String(20))

    assignments: Mapped[list["CourseFaculty"]] = relationship(cascade="all, delete-orphan", passive_deletes=True)
    courses: Mapped[list["Course"]] = relationship(secondary=course_user, back_populates="students")
    mapped_students: Mapped[list["User"]] = relationship(
        secondary=faculty_student, primaryjoin=id == faculty_student.c.faculty_id,
        secondaryjoin=id == faculty_student.c.student_id, back_populates="mapped_faculty")
    mapped_faculty: Mapped[list["User"]] = relationship(
        secondary=faculty_student, primaryjoin=id == faculty_student.c.student_id,
        secondaryjoin=id == faculty_student.c.faculty_id, back_populates="mapped_students")

    def set_role(self, role: str) -> None:
        self.role = role
        self.is_admin = role == "admin"  # kept in sync; role is the source of truth


class Course(Timestamps, Base):
    __tablename__ = "courses"
    id: Mapped[int] = pk()
    code: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(127))
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    students: Mapped[list[User]] = relationship(secondary=course_user, back_populates="courses")


class CourseFaculty(Timestamps, Base):
    __tablename__ = "course_faculty"
    id: Mapped[int] = pk()
    course_id: Mapped[int] = fk("courses.id", ondelete="CASCADE")
    user_id: Mapped[int] = fk("users.id", ondelete="CASCADE")
    dept: Mapped[str | None] = mapped_column(String(64))
    year: Mapped[int | None] = mapped_column(SmallInteger)
    section: Mapped[str | None] = mapped_column(String(16))

    course: Mapped[Course] = relationship()


class Difficulty(Base):
    __tablename__ = "difficulties"
    id: Mapped[int] = pk()
    difficulty: Mapped[str] = mapped_column(String(6))


class Topic(Base):
    __tablename__ = "topics"
    id: Mapped[int] = pk()
    name: Mapped[str] = mapped_column(String(127), unique=True)
    course_id: Mapped[int | None] = mapped_column(Integer, index=True)


class Problem(Base):
    __tablename__ = "problems"
    id: Mapped[int] = pk()
    name: Mapped[str] = mapped_column(String(127), unique=True)
    description: Mapped[str] = mapped_column(Text)
    tc_parameters: Mapped[str] = mapped_column(String(127), default="")
    difficulty_id: Mapped[int] = mapped_column(Integer)
    course_id: Mapped[int | None] = mapped_column(Integer, index=True)
    is_published: Mapped[bool] = mapped_column(Boolean, default=True)
    time_limit_ms: Mapped[int] = mapped_column(Integer, default=2000)
    memory_limit_kb: Mapped[int] = mapped_column(Integer, default=262144)


class Example(Base):
    __tablename__ = "examples"
    id: Mapped[int] = pk()
    problem_id: Mapped[int] = fk("problems.id", ondelete="CASCADE")
    input: Mapped[str] = mapped_column(Text)
    output: Mapped[str] = mapped_column(Text)
    explaination: Mapped[str | None] = mapped_column(Text)  # (sic) existing column name


class Hint(Base):
    __tablename__ = "hints"
    id: Mapped[int] = pk()
    problem_id: Mapped[int] = fk("problems.id", ondelete="CASCADE")
    hint_number: Mapped[int] = mapped_column(SmallInteger)
    brief: Mapped[str] = mapped_column(Text)


class Constraint(Base):
    __tablename__ = "constraints"
    id: Mapped[int] = pk()
    problem_id: Mapped[int] = fk("problems.id", ondelete="CASCADE")
    constraint: Mapped[str] = mapped_column("constraint", Text)


class Scaffold(Base):
    __tablename__ = "scaffholdings"  # (sic) existing table and column names
    id: Mapped[int] = pk()
    language_id: Mapped[int] = mapped_column(SmallInteger)
    scaffholding: Mapped[str | None] = mapped_column(Text)
    problem_id: Mapped[int] = fk("problems.id", ondelete="CASCADE")


class Testcase(Base):
    __tablename__ = "testcases"
    id: Mapped[int] = pk()
    testcase: Mapped[str] = mapped_column(Text)
    problem_id: Mapped[int] = mapped_column(Integer, index=True)
    expected_output: Mapped[str] = mapped_column(Text)
    is_trivial: Mapped[bool] = mapped_column(Boolean)  # true = sample, visible to students


class Submission(Timestamps, Base):
    __tablename__ = "submissions"
    __table_args__ = (Index("submissions_user_problem_index", "user_id", "problem_id"),)
    id: Mapped[int] = pk()
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id"))
    code: Mapped[str | None] = mapped_column(Text)
    language_id: Mapped[int] = mapped_column(SmallInteger)
    status: Mapped[str] = mapped_column(String(16), index=True)  # queued, processing, right, wrong, error, tle
    error: Mapped[str | None] = mapped_column(Text)
    errorneous_tc: Mapped[str | None] = mapped_column(Text)  # (sic)
    expected_output: Mapped[str | None] = mapped_column(Text)
    passed_count: Mapped[int] = mapped_column(Integer, default=0)
    total_count: Mapped[int] = mapped_column(Integer, default=0)
    runtime_ms: Mapped[int | None] = mapped_column(Integer)
