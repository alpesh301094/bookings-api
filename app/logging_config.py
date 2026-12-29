import logging
import re
import time
import uuid
from contextvars import ContextVar

from fastapi import FastAPI, Request
from fastapi.exception_handlers import (
    http_exception_handler,
    request_validation_exception_handler,
)
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

# Each request has its own value here (like Laravel's Context / Log::withContext)
request_id_var: ContextVar[str] = ContextVar("request_id", default="-")

logger = logging.getLogger("app")
VALID_ID = re.compile(r"^[A-Za-z0-9-]{1,64}$")


class RequestIdFilter(logging.Filter):
    """Add the current request id to every log line."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()
        return True


def setup_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s [%(request_id)s] %(message)s")
    )
    handler.addFilter(RequestIdFilter())
    root = logging.getLogger("app")
    root.handlers = [handler]
    root.setLevel(level.upper())
    root.propagate = False


def install(app: FastAPI) -> None:
    @app.middleware("http")
    async def request_context(request: Request, call_next):
        incoming = request.headers.get("X-Request-ID", "")
        # Never trust the client: only accept a safe, short id
        request_id = incoming if VALID_ID.match(incoming) else uuid.uuid4().hex
        token = request_id_var.set(request_id)
        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            # Crash inside the app: log it fully, tell the client almost nothing
            logger.exception(
                "Unhandled error on %s %s", request.method, request.url.path
            )
            response = JSONResponse(
                status_code=500,
                content={"detail": "Internal server error", "request_id": request_id},
            )
        finally:
            ms = (time.perf_counter() - start) * 1000
            logger.info("%s %s done in %.1f ms", request.method, request.url.path, ms)
            request_id_var.reset(token)
        response.headers["X-Request-ID"] = request_id
        return response

    @app.exception_handler(StarletteHTTPException)
    async def on_http_error(request: Request, exc: StarletteHTTPException):
        response = await http_exception_handler(request, exc)  # keeps WWW-Authenticate
        return _with_id(response, request)

    @app.exception_handler(RequestValidationError)
    async def on_validation_error(request: Request, exc: RequestValidationError):
        response = await request_validation_exception_handler(request, exc)
        return _with_id(response, request)


def _with_id(response: JSONResponse, request: Request) -> JSONResponse:
    import json

    body = json.loads(response.body)
    body["request_id"] = request_id_var.get()
    new = JSONResponse(body, status_code=response.status_code)
    for k, v in response.headers.items():
        if k.lower() not in {"content-length", "content-type"}:
            new.headers[k] = v
    return new
