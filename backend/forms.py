"""Reading request bodies (JSON or multipart) and validating them with Pydantic."""
import re
from typing import Annotated

from fastapi import HTTPException, Request
from pydantic import BaseModel, BeforeValidator, ConfigDict, ValidationError
from starlette.datastructures import UploadFile

UNTRIMMED = {"password", "password_confirmation", "current_password"}
EMAIL = re.compile(r"^[^@\s,;<>\"]+@[^@\s,;<>\"]+\.[^@\s,;<>\"]+$")
MAX_UPLOAD = 10 * 1024 * 1024


class FormError(Exception):
    """Field errors, {field: message}. Turned into a redirect (pages) or a 422 (JSON)."""

    def __init__(self, errors: dict[str, str]):
        self.errors = errors


class Upload:
    def __init__(self, name: str, content: bytes):
        self.name = name
        self.content = content
        self.extension = name.rsplit(".", 1)[-1].lower() if "." in name else ""


def _clean(value, key: str = ""):
    """Trim strings and turn blank ones into None (passwords are left alone)."""
    if isinstance(value, str):
        if key in UNTRIMMED:
            return value
        return value.strip() or None
    if isinstance(value, dict):
        return {k: _clean(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [_clean(v, key) for v in value]
    return value


def _listify(node):
    if not isinstance(node, dict):
        return node
    node = {k: _listify(v) for k, v in node.items()}
    if node and all(k.isdigit() for k in node) and sorted(map(int, node)) == list(range(len(node))):
        return [node[str(i)] for i in range(len(node))]
    return node


def _nest(pairs) -> dict:
    """`examples[0][input]` style multipart keys into nested data."""
    root: dict = {}
    for key, value in pairs:
        head, _, rest = key.partition("[")
        parts = [head] + (re.findall(r"([^\]\[]*)\]", rest) if rest else [])
        node = root
        for i, part in enumerate(parts):
            part = part if part != "" else str(len(node))
            if i == len(parts) - 1:
                node[part] = value
            else:
                if not isinstance(node.get(part), dict):
                    node[part] = {}
                node = node[part]
    return {k: _listify(v) for k, v in root.items()}


async def payload(request: Request) -> dict:
    """FastAPI dependency: the request body as a dict; uploaded files become `Upload` objects."""
    content_type = request.headers.get("content-type", "")
    length = request.headers.get("content-length", "0")
    if length.isdigit() and int(length) > MAX_UPLOAD + 1024 * 1024:
        raise HTTPException(413, "Upload too large.")
    if content_type.startswith(("multipart/form-data", "application/x-www-form-urlencoded")):
        form = await request.form(max_files=5, max_fields=5000)
        pairs = []
        for key, value in form.multi_items():
            if isinstance(value, UploadFile):
                if not value.filename:
                    continue
                content = await value.read()
                if len(content) > MAX_UPLOAD:
                    raise HTTPException(413, "Upload too large.")
                value = Upload(value.filename, content)
            pairs.append((key, value))
        data = _nest(pairs)
    else:
        try:
            data = await request.json() if await request.body() else {}
        except ValueError:
            raise HTTPException(400, "Invalid JSON.")
    return _clean(data) if isinstance(data, dict) else {}


class Form(BaseModel):
    model_config = ConfigDict(extra="ignore", arbitrary_types_allowed=True)


def _as_list(value):
    if value is None:
        return []
    if isinstance(value, dict):
        return list(value.values())
    return value


def _email(value):
    if value is not None and (not isinstance(value, str) or not EMAIL.match(value)):
        raise ValueError("must be a valid email address")
    return value


Email = Annotated[str, BeforeValidator(_email)]
ListOf = BeforeValidator(_as_list)


def _message(error: dict) -> str:
    field = ".".join(str(part) for part in error["loc"])
    label = field.replace("_", " ")
    kind, context = error["type"], error.get("ctx", {})
    if kind == "missing" or error.get("input") is None:
        return f"The {label} field is required."
    if kind == "string_too_long":
        return f"The {label} field must not be greater than {context['max_length']} characters."
    if kind == "string_too_short":
        return f"The {label} field must be at least {context['min_length']} characters."
    if kind == "too_long":
        return f"The {label} field must not have more than {context['max_length']} items."
    if kind == "too_short":
        return f"The {label} field must have at least {context['min_length']} items."
    if kind in ("greater_than_equal", "less_than_equal"):
        word, limit = ("at least", context.get("ge")) if kind.startswith("greater") else ("at most", context.get("le"))
        return f"The {label} field must be {word} {limit}."
    if kind.startswith("int"):
        return f"The {label} field must be an integer."
    if kind == "value_error":
        return f"The {label} field {error['msg'].removeprefix('Value error, ')}."
    return f"The {label} field is invalid."


def validate(model: type[Form], data: dict) -> Form:
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        errors: dict[str, str] = {}
        for error in exc.errors():
            errors.setdefault(".".join(str(part) for part in error["loc"]), _message(error))
        raise FormError(errors)


def require_upload(data: dict, key: str, extensions: tuple[str, ...], max_mb: int) -> Upload:
    file = data.get(key)
    if not isinstance(file, Upload):
        raise FormError({key: f"The {key} field is required."})
    if file.extension not in extensions:
        raise FormError({key: f"The {key} field must be a file of type: {', '.join(extensions)}."})
    if len(file.content) > max_mb * 1024 * 1024:
        raise FormError({key: f"The {key} field must not be greater than {max_mb} MB."})
    return file
