"""Judging jobs. They run on RQ workers in production and in a background thread for local development."""
import logging
import time

from sqlalchemy import select

from .cache import cache
from .db import SessionLocal
from .models import Problem, Submission, Testcase
from .services import judge
from .services.activity import mark_explored

log = logging.getLogger("codeprince.jobs")
RUN_TTL = 600


def run_key(run_id: str) -> str:
    return f"run:{run_id}"


def run_samples(run_id: str, problem_id: int, language_id: int, code: str, inputs: list[str]) -> None:
    """The "Run" button: executes the student's code on sample / custom inputs and stores the outcome for polling."""
    key = run_key(run_id)
    state = cache.get(key)
    if not state:
        return
    cache.put(key, {**state, "status": "running"}, RUN_TTL)
    try:
        with SessionLocal() as db:
            problem = db.get(Problem, problem_id)
            samples = {t.testcase: t.expected_output for t in db.scalars(
                select(Testcase).where(Testcase.problem_id == problem_id, Testcase.is_trivial.is_(True)))}
        raw = judge.run_batch(problem, language_id, code, inputs, "status_id,stdout,stderr,compile_output,time")

        results = []
        for stdin, r in zip(inputs, raw):
            out = judge.unb64(r.get("stdout"))
            err = judge.unb64(r.get("compile_output")) or judge.unb64(r.get("stderr"))
            expected = samples.get(stdin)
            results.append({
                "status_id": r.get("status_id"),
                "output": out,
                "error": "Time Limit Exceeded" if r.get("status_id") == 5 else (err or None),
                "time": None if r.get("time") is None else round(float(r["time"]) * 1000),
                "passed": None if expected is None else (out or "").strip() == expected.strip(),
            })
    except Exception as exc:
        log.warning("Run failed: %s", exc)
        cache.put(key, {**state, "status": "error",
                        "message": "The judge is busy or unavailable. Please try again in a moment."}, RUN_TTL)
        return
    cache.put(key, {**state, "status": "done", "results": results}, RUN_TTL)


def run_interrupted(run_id: str) -> None:
    state = cache.get(run_key(run_id)) or {}
    cache.put(run_key(run_id), {**state, "status": "error", "message": "Running was interrupted. Please try again."}, RUN_TTL)


def _finish(db, submission: Submission, status: str, error: str | None = None, failed_input: str | None = None,
            expected: str | None = None, passed: int = 0, runtime: int | None = None) -> None:
    submission.status = status
    submission.error = error
    submission.errorneous_tc = failed_input
    submission.expected_output = expected
    submission.passed_count = passed
    submission.runtime_ms = runtime
    if status == "right":
        mark_explored(db, submission.user_id, submission.problem_id, "solved")
    db.commit()


def judge_submission(submission_id: int) -> None:
    """Runs a submission against every test case (hidden ones included) and records the verdict."""
    with SessionLocal() as db:
        submission = db.get(Submission, submission_id)
        if not submission:
            return
        problem = db.get(Problem, submission.problem_id)
        submission.status = "processing"
        db.commit()

        cases = list(db.scalars(select(Testcase).where(Testcase.problem_id == problem.id).order_by(Testcase.id)))
        if not cases:
            return _finish(db, submission, "error", "This problem has no test cases yet.")
        try:
            results = judge.run_batch(problem, submission.language_id, submission.code,
                                      [c.testcase for c in cases], "status_id,status,stdout,stderr,compile_output,time")
        except Exception as exc:
            log.error("Judge0 failure: %s", exc)
            return _finish(db, submission, "error", "The judge is currently unavailable. Please submit again shortly.")

        passed, runtime = 0, 0
        status, error, failed_input, expected = "right", None, None, None
        for i, case in enumerate(cases):
            r = results[i] if i < len(results) else {"status_id": 13}
            runtime = max(runtime, round(float(r.get("time") or 0) * 1000))
            sid = r.get("status_id", 13)
            if sid == 3 and judge.same_output(judge.unb64(r.get("stdout")), case.expected_output):
                passed += 1
                continue
            if status != "right":
                continue  # keep the first failure only
            failed_input, expected = case.testcase, case.expected_output
            if sid == 3:
                status, error = "wrong", None
            elif sid == 5:
                status, error = "tle", "Time Limit Exceeded"
            elif sid == 6:
                status, error = "error", judge.unb64(r.get("compile_output")) or "Compilation error"
            else:
                status = "error"
                error = (judge.unb64(r.get("stderr")) or judge.unb64(r.get("compile_output"))
                         or (r.get("status") or {}).get("description") or "Runtime error")
        _finish(db, submission, status, error, failed_input, expected, passed, runtime)


def submission_interrupted(submission_id: int) -> None:
    """A crash, timeout or killed worker must never leave a submission "processing" forever."""
    with SessionLocal() as db:
        submission = db.get(Submission, submission_id)
        if submission and submission.status in ("queued", "processing"):
            _finish(db, submission, "error", "Judging was interrupted. Please submit again.")


# RQ failure callbacks: (job, connection, exception type, value, traceback)
def on_run_failure(job, *_):
    run_interrupted(job.args[0])


def on_submit_failure(job, *_):
    submission_interrupted(job.args[0])
