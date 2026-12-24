"""Server-side sessions (kept in the cache) plus CSRF protection using the XSRF-TOKEN cookie Axios understands."""
import hmac
import secrets
from urllib.parse import unquote

from fastapi import Request
from starlette.responses import Response

from . import config
from .cache import cache

REMEMBER_LIFETIME = 60 * 60 * 24 * 30
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


class Session(dict):
    def __init__(self, sid: str | None, data: dict):
        super().__init__(data)
        self.sid = sid or secrets.token_urlsafe(32)
        self.previous: str | None = None
        self.setdefault("csrf", secrets.token_urlsafe(32))

    def regenerate(self) -> None:
        """New id and CSRF token (on login): defeats session fixation."""
        self.previous = self.previous or self.sid
        self.sid = secrets.token_urlsafe(32)
        self["csrf"] = secrets.token_urlsafe(32)

    def invalidate(self) -> None:
        self.clear()
        self.regenerate()

    def flash(self, **values) -> None:
        self.setdefault("flash", {}).update(values)


async def session_middleware(request: Request, call_next):
    if request.url.path.startswith(("/build/", "/images/")) or request.url.path == "/up":
        return await call_next(request)

    sid = request.cookies.get(config.SESSION_COOKIE)
    data = cache.get(f"session:{sid}") if sid else None
    session = Session(sid if data is not None else None, data or {})
    request.state.session = session

    if request.method not in SAFE_METHODS:
        sent = unquote(request.headers.get("x-xsrf-token", ""))
        if not sent or not hmac.compare_digest(sent.encode(), session["csrf"].encode()):
            response: Response = Response('{"message":"CSRF token mismatch."}', 419, media_type="application/json")
        else:
            response = await call_next(request)
    else:
        response = await call_next(request)

    remember = bool(session.get("remember"))
    ttl = REMEMBER_LIFETIME if remember else config.SESSION_LIFETIME
    if session.previous:
        cache.forget(f"session:{session.previous}")
    cache.put(f"session:{session.sid}", dict(session), ttl)
    options = dict(max_age=ttl, secure=config.COOKIE_SECURE, samesite="lax", path="/")
    response.set_cookie(config.SESSION_COOKIE, session.sid, httponly=True, **options)
    response.set_cookie("XSRF-TOKEN", session["csrf"], httponly=False, **options)
    return response
