"""Dispatches judging jobs: RQ on Redis (production), a thread pool (local), or inline (tests)."""
import logging
from concurrent.futures import ThreadPoolExecutor

from . import config, jobs

log = logging.getLogger("codeprince.queue")
_threads: ThreadPoolExecutor | None = None


def _guarded(job, failed, args) -> None:
    try:
        job(*args)
    except Exception:
        log.exception("Judging job failed")
        failed(args[0])


def _dispatch(name: str, job, failed, on_failure, args: tuple, timeout: int) -> None:
    global _threads
    if config.QUEUE_DRIVER == "redis":
        import redis
        from rq import Callback, Queue
        Queue(name, connection=redis.Redis.from_url(config.redis_url(0))).enqueue(
            job, args=args, job_timeout=timeout, on_failure=Callback(on_failure), result_ttl=0)
    elif config.QUEUE_DRIVER == "sync":
        _guarded(job, failed, args)
    else:
        _threads = _threads or ThreadPoolExecutor(max_workers=4, thread_name_prefix="judge")
        _threads.submit(_guarded, job, failed, args)


def run_samples(run_id: str, problem_id: int, language_id: int, code: str, inputs: list[str]) -> None:
    _dispatch(config.QUEUE_RUN, jobs.run_samples, jobs.run_interrupted, jobs.on_run_failure,
              (run_id, problem_id, language_id, code, inputs), 110)


def judge_submission(submission_id: int) -> None:
    _dispatch(config.QUEUE_SUBMIT, jobs.judge_submission, jobs.submission_interrupted, jobs.on_submit_failure,
              (submission_id,), 120)
