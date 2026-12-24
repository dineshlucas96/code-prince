import hashlib
import hmac
import secrets
import string

import bcrypt

from . import config


def _bytes(password: str) -> bytes:
    return password.encode()[:72]  # bcrypt's limit (PHP truncated the same way)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_bytes(password), bcrypt.gensalt()).decode()


def check_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(_bytes(password), hashed.encode())  # accepts Laravel's $2y$ hashes
    except ValueError:
        return False


def temporary_password(length: int = 10) -> str:
    """Random letters and digits, always at least one of each."""
    alphabet = string.ascii_letters + string.digits
    while True:
        password = "".join(secrets.choice(alphabet) for _ in range(length))
        if any(c.isdigit() for c in password) and any(c.isalpha() for c in password):
            return password


def fingerprint(value: str) -> str:
    return hmac.new(config.APP_KEY.encode(), value.encode(), hashlib.sha256).hexdigest()
