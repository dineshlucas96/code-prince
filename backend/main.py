"""Code Prince: FastAPI application. Run with `uvicorn backend.main:app`."""
import html
import logging
import mimetypes
from urllib.parse import quote

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from starlette.exceptions import HTTPException

from . import config
from .db import SessionLocal
from .deps import NotAuthenticated, Redirect
from .forms import FormError
from .inertia import MANIFEST, asset_version, back, current_url, is_inertia, redirect
from .routers import admin_content, admin_people, auth, faculty, problems, profile, submissions
from .sessions import session_middleware

# some Windows registries map .js to text/plain, which browsers refuse to run as a module
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/css", ".css")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

if config.PRODUCTION and not config.env("APP_KEY"):
    raise RuntimeError("APP_KEY must be set in production (openssl rand -hex 32).")

if config.PRODUCTION and config.CACHE_DRIVER != "redis":
    raise RuntimeError("CACHE_DRIVER=redis is required in production: web processes must share sessions.")

app = FastAPI(title=config.APP_NAME, docs_url=None if config.PRODUCTION else "/api/docs", redoc_url=None,
              openapi_url=None if config.PRODUCTION else "/api/openapi.json")


def wants_json(request: Request) -> bool:
    return not is_inertia(request) and "application/json" in request.headers.get("accept", "")


def error_page(request: Request, status: int, message: str):
    if wants_json(request):
        return JSONResponse({"message": message}, status)
    return HTMLResponse(
        f'<!DOCTYPE html><title>{status}</title><body style="font-family:system-ui;display:grid;place-items:center;'
        f'min-height:90vh;color:#334155"><div><h1>{status}</h1><p>{html.escape(message)}</p>'
        '<a href="/">Back to Code Prince</a></div>', status)


@app.exception_handler(NotAuthenticated)
def unauthenticated(request: Request, _: NotAuthenticated):
    if wants_json(request):
        return JSONResponse({"message": "Unauthenticated."}, 401)
    if request.method == "GET":
        request.state.session["intended"] = current_url(request)
    return redirect(request, "/login")


@app.exception_handler(Redirect)
def redirected(request: Request, exc: Redirect):
    return redirect(request, exc.url)


@app.exception_handler(FormError)
def form_error(request: Request, exc: FormError):
    if wants_json(request):
        first = next(iter(exc.errors.values()))
        return JSONResponse({"message": first, "errors": {k: [v] for k, v in exc.errors.items()}}, 422)
    return back(request, errors=exc.errors)


@app.exception_handler(HTTPException)
def http_error(request: Request, exc: HTTPException):
    return error_page(request, exc.status_code, str(exc.detail))


@app.exception_handler(RequestValidationError)
def bad_path(request: Request, _: RequestValidationError):
    return error_page(request, 404, "Not found.")  # e.g. /problems/abc


@app.middleware("http")
async def asset_refresh(request: Request, call_next):
    """After a new frontend build, open tabs do one full reload."""
    if (request.method == "GET" and is_inertia(request) and MANIFEST.exists()
            and request.headers.get("x-inertia-version") not in (None, asset_version())):
        return HTMLResponse("", 409, headers={"X-Inertia-Location": quote(current_url(request), safe="/?=&%")})
    return await call_next(request)


app.middleware("http")(session_middleware)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    return response


@app.get("/up", include_in_schema=False)
def health():
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))
    return {"status": "ok"}


# {name: [path, is_get]} for the JavaScript route() helper, so paths are written down only once.
app.state.route_table = {}
for module in (auth, profile, problems, submissions, faculty, admin_people, admin_content):
    app.include_router(module.router)
    for route in module.router.routes:
        app.state.route_table[route.name] = [route.path, "GET" in route.methods]

public = config.ROOT / "public"
app.mount("/build", StaticFiles(directory=public / "build", check_dir=False), name="build")
app.mount("/images", StaticFiles(directory=public / "images", check_dir=False), name="images")


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return FileResponse(public / "favicon.ico")


@app.get("/robots.txt", include_in_schema=False)
def robots():
    return FileResponse(public / "robots.txt")
