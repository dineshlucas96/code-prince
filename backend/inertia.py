"""The server half of the Inertia.js protocol, so the existing Vue pages work unchanged."""
import hashlib
import html
import json
from datetime import datetime
from urllib.parse import urlencode, urlsplit

from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from . import config

MANIFEST = config.ROOT / "public" / "build" / "manifest.json"
ENTRY = "resources/js/app.js"


def jsonable(value):
    """Plain JSON data; ORM rows become dicts of their columns (never password fields)."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, datetime):
        return value.isoformat(timespec="seconds") + "Z"
    if isinstance(value, dict):
        return {k: jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [jsonable(v) for v in value]
    if hasattr(value, "__table__"):
        return {attr.key: jsonable(getattr(value, attr.key)) for attr in value.__mapper__.column_attrs
                if attr.key not in ("password", "remember_token")}
    if hasattr(value, "_asdict"):
        return jsonable(value._asdict())
    raise TypeError(f"Cannot serialise {type(value)!r}")


def asset_version() -> str:
    try:
        return hashlib.md5(MANIFEST.read_bytes()).hexdigest()
    except FileNotFoundError:
        return "dev"


def is_inertia(request: Request) -> bool:
    return request.headers.get("x-inertia") == "true"


def current_url(request: Request) -> str:
    query = request.url.query
    return request.url.path + (f"?{query}" if query else "")


def _assets() -> str:
    if config.VITE_DEV_SERVER:
        base = html.escape(config.VITE_DEV_SERVER.rstrip("/"))
        return (f'<script type="module" src="{base}/@vite/client"></script>'
                f'<script type="module" src="{base}/{ENTRY}"></script>')
    try:
        manifest = json.loads(MANIFEST.read_text())
    except FileNotFoundError:
        return "<script>document.body.textContent='Frontend not built: run npm install && npm run build';</script>"
    entry = manifest[ENTRY]
    tags = [f'<link rel="stylesheet" href="/build/{css}">' for css in entry.get("css", [])]
    tags.append(f'<script type="module" src="/build/{entry["file"]}"></script>')
    return "".join(tags)


def _script_json(value) -> str:
    return json.dumps(value).replace("<", "\\u003c")


def render(request: Request, component: str, props: dict | None = None, status: int = 200):
    session = request.state.session
    user = getattr(request.state, "user", None)
    flash = session.pop("flash", {})
    errors = flash.get("errors", {})
    bag = request.headers.get("x-inertia-error-bag")
    shared = {
        "auth": {"user": None if user is None else {
            "id": user.id, "name": user.name, "email": user.email, "is_admin": user.is_admin,
            "role": user.role, "avatar_image": user.avatar_image}},
        "flash": {k: flash.get(k) for k in ("success", "error", "import_errors")},
        "errors": {bag: errors} if bag and errors else errors,
    }
    page = {
        "component": component,
        "props": jsonable({**shared, **(props or {})}),
        "url": current_url(request),
        "version": asset_version(),
    }

    partial = request.headers.get("x-inertia-partial-data")
    if partial and request.headers.get("x-inertia-partial-component") == component:
        keep = set(partial.split(",")) | {"errors"}
        page["props"] = {k: v for k, v in page["props"].items() if k in keep}

    if is_inertia(request):
        return JSONResponse(page, status, headers={"X-Inertia": "true", "Vary": "X-Inertia"})

    document = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title inertia>{html.escape(config.APP_NAME)}</title>
    <link rel="icon" href="/favicon.ico">
    <script>
        (function () {{
            var t = localStorage.getItem('theme') || 'light';
            if (t === 'dark') document.documentElement.classList.add('dark');
        }})();
    </script>
    <script>window.__routes = {_script_json(request.app.state.route_table)}; window.__appName = {_script_json(config.APP_NAME)};</script>
</head>
<body class="font-sans antialiased">
    <div id="app" data-page="{html.escape(json.dumps(page), quote=True)}"></div>
    {_assets()}
</body>
</html>"""
    return HTMLResponse(document, status)


def redirect(request: Request, url: str, **flash):
    if flash:
        request.state.session.flash(**flash)
    # 303 makes the browser follow PUT/PATCH/DELETE redirects with a GET
    return RedirectResponse(url, 303 if request.method != "GET" else 302)


def back(request: Request, **flash):
    """Redirect to the page the request came from (same site only)."""
    referer = urlsplit(request.headers.get("referer", ""))
    url = "/"
    if referer.path.startswith("/") and not referer.path.startswith("//") and referer.netloc in ("", request.url.netloc):
        url = referer.path + (f"?{referer.query}" if referer.query else "")
    return redirect(request, url, **flash)


def paginate(request: Request, items: list, total: int, page: int, per_page: int) -> dict:
    """Same shape as the Laravel paginator the Pagination component expects."""
    last = max(1, -(-total // per_page))

    def url(number: int) -> str:
        query = dict(request.query_params)
        query["page"] = str(number)
        return f"{request.url.path}?{urlencode(query)}"

    start = (page - 1) * per_page
    return {
        "data": items, "total": total, "per_page": per_page, "current_page": page, "last_page": last,
        "from": start + 1 if items else None, "to": start + len(items) if items else None,
        "prev_page_url": url(page - 1) if page > 1 else None,
        "next_page_url": url(page + 1) if page < last else None,
    }


def page_number(request: Request) -> int:
    value = request.query_params.get("page", "")
    return max(1, int(value)) if value.isdigit() else 1
