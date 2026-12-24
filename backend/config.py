"""Settings, read from the environment (and `.env`). Variable names match the previous Laravel `.env`."""
import os
import secrets
from pathlib import Path
from urllib.parse import quote

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def env(name: str, default: str = "") -> str:
    value = os.environ.get(name)
    return default if value is None or value in ("", "null") else value


APP_NAME = env("APP_NAME", "Code Prince")
APP_ENV = env("APP_ENV", "local")
APP_URL = env("APP_URL", "http://localhost:8000").rstrip("/")
APP_KEY = env("APP_KEY") or secrets.token_hex(32)
PRODUCTION = APP_ENV == "production"


def _database_url() -> str:
    if env("DATABASE_URL"):
        return env("DATABASE_URL")
    if env("DB_CONNECTION", "sqlite") == "mysql":
        user = quote(env("DB_USERNAME", "root"), safe="")
        password = quote(env("DB_PASSWORD"), safe="")
        return (f"mysql+pymysql://{user}:{password}@{env('DB_HOST', '127.0.0.1')}:{env('DB_PORT', '3306')}"
                f"/{env('DB_DATABASE', 'codeprince')}?charset=utf8mb4")
    path = env("DB_DATABASE")
    if not path.endswith((".sqlite", ".db")):
        path = str(ROOT / "database" / "database.sqlite")
    return f"sqlite:///{path}"


DATABASE_URL = _database_url()


def redis_url(db: int) -> str:
    password = env("REDIS_PASSWORD")
    auth = f":{quote(password, safe='')}@" if password else ""
    return f"redis://{auth}{env('REDIS_HOST', '127.0.0.1')}:{env('REDIS_PORT', '6379')}/{db}"


# Sessions, run results and rate limits: "redis" (required with more than one web process) or "memory".
CACHE_DRIVER = "redis" if env("CACHE_DRIVER") == "redis" else "memory"
# Judging jobs: "redis" (separate workers), "thread" (background thread in the web process) or "sync".
QUEUE_DRIVER = env("QUEUE_CONNECTION", "thread")
QUEUE_RUN = env("JUDGE_QUEUE_RUN", "default")
QUEUE_SUBMIT = env("JUDGE_QUEUE_SUBMIT", "default")

SESSION_LIFETIME = int(env("SESSION_LIFETIME", "120")) * 60
SESSION_COOKIE = "codeprince_session"
COOKIE_SECURE = APP_URL.startswith("https://")

JUDGE0_URL = env("JUDGE0_URL", "http://" + env("JUDGE0_DOMAIN", "localhost:2358")).rstrip("/")
JUDGE0_AUTH_TOKEN = env("JUDGE0_AUTH_TOKEN")

# "min_memory_kb": JVM / V8 reserve a lot of address space, and without cgroups (Docker Desktop)
# Judge0 enforces memory per process, so these runtimes need a higher floor than the problem's limit.
LANGUAGES = [
    {"id": 71, "key": "python", "name": "Python 3", "ace": "python"},
    {"id": 62, "key": "java", "name": "Java", "ace": "java", "min_memory_kb": 2000000},
    {"id": 54, "key": "cpp", "name": "C++", "ace": "c_cpp"},
    {"id": 50, "key": "c", "name": "C", "ace": "c_cpp"},
    {"id": 63, "key": "javascript", "name": "JavaScript", "ace": "javascript", "min_memory_kb": 1048576},
]
LANGUAGE_IDS = [lang["id"] for lang in LANGUAGES]
MAX_CODE_BYTES = 65535
SUBMISSIONS_PER_MINUTE = 10  # per user
RUN_PER_MINUTE = 30  # per user

MAIL_MAILER = env("MAIL_MAILER", "log")  # smtp | log | memory (tests)
MAIL_HOST = env("MAIL_HOST", "localhost")
MAIL_PORT = int(env("MAIL_PORT", "587"))
MAIL_USERNAME = env("MAIL_USERNAME")
MAIL_PASSWORD = env("MAIL_PASSWORD")
MAIL_ENCRYPTION = env("MAIL_ENCRYPTION")  # tls (STARTTLS) | ssl | empty
MAIL_FROM_ADDRESS = env("MAIL_FROM_ADDRESS", "hello@example.com")
MAIL_FROM_NAME = env("MAIL_FROM_NAME", APP_NAME).replace("${APP_NAME}", APP_NAME)

VITE_DEV_SERVER = env("VITE_DEV_SERVER")  # e.g. http://localhost:5173 while running `npm run dev`
