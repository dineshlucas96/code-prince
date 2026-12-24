"""
Command line tasks:
  python -m backend.manage migrate [--seed]          create missing tables (and demo data with --seed)
  python -m backend.manage difficulties              seed Easy / Medium / Hard only
  python -m backend.manage create-admin EMAIL [NAME] create or promote an administrator
  python -m backend.manage worker [--queues a,b]     run a judging worker (QUEUE_CONNECTION=redis)
"""
import argparse
import getpass
import sys

from sqlalchemy import select

from . import config
from .db import Base, SessionLocal, engine
from .models import User
from .security import hash_password
from .seed import seed_demo, seed_difficulties


def migrate() -> None:
    if config.DATABASE_URL.startswith("sqlite:///"):
        from pathlib import Path
        Path(config.DATABASE_URL.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_difficulties(db)
    print("Database is ready.")


def create_admin(email: str, name: str) -> int:
    email = email.strip().lower()
    password = getpass.getpass("Password (min 10 chars): ")
    if len(password) < 10:
        print("Password too short.", file=sys.stderr)
        return 1
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        if not user:
            user = User(email=email, name=name)
            db.add(user)
        user.password = hash_password(password)
        user.set_role("admin")
        db.commit()
    print(f"Admin ready: {email}")
    return 0


def worker(queues: str) -> None:
    if config.QUEUE_DRIVER != "redis" or config.CACHE_DRIVER != "redis":
        sys.exit("Workers need QUEUE_CONNECTION=redis and CACHE_DRIVER=redis.")
    import redis
    from rq import Worker
    Worker(queues.split(","), connection=redis.Redis.from_url(config.redis_url(0))).work()


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m backend.manage", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("migrate").add_argument("--seed", action="store_true")
    commands.add_parser("difficulties")
    admin = commands.add_parser("create-admin")
    admin.add_argument("email")
    admin.add_argument("name", nargs="?", default="Admin")
    commands.add_parser("worker").add_argument("--queues", default=",".join(
        dict.fromkeys([config.QUEUE_SUBMIT, config.QUEUE_RUN, "default"])))
    args = parser.parse_args()

    if args.command == "migrate":
        migrate()
        if args.seed:
            seed_demo()
    elif args.command == "difficulties":
        with SessionLocal() as db:
            seed_difficulties(db)
    elif args.command == "create-admin":
        return create_admin(args.email, args.name)
    else:
        worker(args.queues)
    return 0


if __name__ == "__main__":
    sys.exit(main())
