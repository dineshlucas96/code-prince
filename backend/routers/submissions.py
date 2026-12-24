"""Run and Submit (JSON API used by the editor)."""
import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import config, jobs, queue
from ..cache import cache
from ..db import get_db, now
from ..deps import can_access_problem, current_user, find, throttle
from ..forms import Form, payload, validate
from ..inertia import jsonable
from ..models import Problem, Submission, Testcase, User
from ..services.activity import mark_explored

router = APIRouter()


class CodeForm(Form):
    language_id: int
    code: str = Field(max_length=config.MAX_CODE_BYTES)

    @field_validator("language_id")
    @classmethod
    def known_language(cls, value):
        if value not in config.LANGUAGE_IDS:
            raise ValueError("is not a supported language")
        return value


class RunForm(CodeForm):
    inputs: list[str | None] = Field(min_length=1, max_length=5)

    @field_validator("inputs")
    @classmethod
    def input_sizes(cls, values):
        if any(v and len(v) > 10000 for v in values):
            raise ValueError("entries must not be greater than 10000 characters")
        return values


def authorised_problem(db: Session, user: User, problem_id: int) -> Problem:
    problem = find(db, Problem, problem_id)
    if not can_access_problem(db, user, problem):
        raise HTTPException(403, "You are not enrolled in this course.")
    return problem


@router.post("/problems/{problem_id}/run", name="problems.run")
def run(problem_id: int, data: dict = Depends(payload), user: User = Depends(current_user),
        db: Session = Depends(get_db)):
    """Queue a run on the student's own (sample / custom) inputs. Never touches hidden tests."""
    throttle(f"judge-run:{user.id}", config.RUN_PER_MINUTE)
    problem = authorised_problem(db, user, problem_id)
    form = validate(RunForm, data)
    run_id = str(uuid.uuid4())
    cache.put(jobs.run_key(run_id), {"status": "queued", "user_id": user.id, "problem_id": problem.id}, jobs.RUN_TTL)
    queue.run_samples(run_id, problem.id, form.language_id, form.code, [v or "" for v in form.inputs])
    return JSONResponse({"id": run_id, "status": "queued"}, 202)


@router.get("/problems/{problem_id}/run/{run_id}", name="problems.run.status")
def run_status(problem_id: int, run_id: str, user: User = Depends(current_user)):
    state = cache.get(jobs.run_key(run_id))
    if not state or state.get("user_id") != user.id or state.get("problem_id") != problem_id:
        raise HTTPException(404, "Not found.")
    return {k: v for k, v in state.items() if k not in ("user_id", "problem_id")}


def present(db: Session, submission: Submission, with_code: bool = False) -> dict:
    # Only reveal failing test data when that test is a visible sample.
    is_sample = submission.errorneous_tc is not None and db.scalar(select(Testcase.id).where(
        Testcase.problem_id == submission.problem_id, Testcase.is_trivial.is_(True),
        Testcase.testcase == submission.errorneous_tc).limit(1)) is not None
    keys = ("id", "status", "language_id", "passed_count", "total_count", "runtime_ms", "error", "created_at")
    return jsonable({
        **{k: getattr(submission, k) for k in keys},
        "errorneous_tc": submission.errorneous_tc if is_sample else None,
        "expected_output": submission.expected_output if is_sample else None,
        "code": submission.code if with_code else None,
    })


@router.post("/problems/{problem_id}/submit", name="problems.submit")
def submit(problem_id: int, data: dict = Depends(payload), user: User = Depends(current_user),
           db: Session = Depends(get_db)):
    """Queue a full judging of the code against every test case."""
    throttle(f"judge-submit:{user.id}", config.SUBMISSIONS_PER_MINUTE)
    problem = authorised_problem(db, user, problem_id)
    form = validate(CodeForm, data)
    submission = Submission(
        user_id=user.id, problem_id=problem.id, language_id=form.language_id, code=form.code, status="queued",
        total_count=db.scalar(select(func.count()).select_from(Testcase).where(Testcase.problem_id == problem.id)))
    db.add(submission)
    mark_explored(db, user.id, problem.id, "attempted")
    db.commit()
    body = present(db, submission)
    queue.judge_submission(submission.id)
    return JSONResponse(body, 202)


@router.get("/submissions/{submission_id}", name="submissions.show")
def show(submission_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    submission = find(db, Submission, submission_id)
    if submission.user_id != user.id and user.role != "admin":
        raise HTTPException(403, "Not allowed.")
    # Anything still pending after 5 minutes lost its worker (restart, crash): close it so the page stops waiting.
    if submission.status in ("queued", "processing") and submission.created_at < now() - timedelta(minutes=5):
        submission.status, submission.error = "error", "Judging was interrupted. Please submit again."
        db.commit()
    return present(db, submission, with_code=True)


@router.get("/problems/{problem_id}/submissions", name="problems.submissions")
def history(problem_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    problem = authorised_problem(db, user, problem_id)
    rows = db.scalars(select(Submission).where(Submission.user_id == user.id, Submission.problem_id == problem.id)
                      .order_by(Submission.id.desc()).limit(50))
    keys = ("id", "status", "language_id", "runtime_ms", "passed_count", "total_count", "created_at")
    return jsonable([{k: getattr(s, k) for k in keys} for s in rows])
