from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

STATUS_CODES = {
    400: "bad_request",
    401: "unauthenticated",
    403: "forbidden",
    404: "not_found",
    409: "conflict",
    422: "validation_error",
    503: "unavailable",
}


def error_body(request: Request, status: int, message: str, errors: dict | None = None) -> dict:
    body = {
        "code": STATUS_CODES.get(status, "internal_error" if status >= 500 else "request_error"),
        "message": message,
        "request_id": getattr(request.state, "request_id", None),
    }
    if errors:
        body["errors"] = errors
    return body


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        message = exc.detail if isinstance(exc.detail, str) else "Request failed"
        return JSONResponse(
            error_body(request, exc.status_code, message), status_code=exc.status_code
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        errors: dict[str, list[str]] = {}
        for item in exc.errors():
            loc = [str(part) for part in item["loc"] if part != "body"]
            errors.setdefault(".".join(loc) or "body", []).append(item["msg"])
        message = next(iter(errors.values()))[0] if errors else "Invalid request"
        return JSONResponse(
            error_body(request, 422, message, errors),
            status_code=422,
        )
