import hashlib
import hmac
import secrets
from uuid import UUID

from fastapi import HTTPException, Request, Response
from pwdlib import PasswordHash
from redis.asyncio import Redis

from app.core.config import Settings

password_hash = PasswordHash.recommended()
SESSION_COOKIE = "session"
CSRF_COOKIE = "csrf"
CSRF_HEADER = "x-csrf-token"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return password_hash.verify(password, hashed)


def new_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def session_key(settings: Settings, session_id: str) -> str:
    digest = hmac.new(
        settings.session_secret.get_secret_value().encode(),
        session_id.encode(),
        hashlib.sha256,
    ).hexdigest()
    return f"session:{digest}"


async def create_session(redis: Redis, settings: Settings, user_id: UUID) -> str:
    session_id = secrets.token_urlsafe(32)
    await redis.set(
        session_key(settings, session_id), str(user_id), ex=settings.session_ttl_seconds
    )
    return session_id


async def read_session(redis: Redis, settings: Settings, session_id: str | None) -> UUID | None:
    if not session_id:
        return None
    value = await redis.get(session_key(settings, session_id))
    if not value:
        return None
    return UUID(value.decode() if isinstance(value, bytes) else value)


async def delete_session(redis: Redis, settings: Settings, session_id: str | None) -> None:
    if session_id:
        await redis.delete(session_key(settings, session_id))


def set_auth_cookies(
    response: Response, settings: Settings, session_id: str, csrf_token: str
) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        session_id,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.session_ttl_seconds,
        path="/",
    )
    response.set_cookie(
        CSRF_COOKIE,
        csrf_token,
        httponly=False,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.session_ttl_seconds,
        path="/",
    )


def clear_auth_cookies(response: Response, settings: Settings) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/", secure=settings.cookie_secure, samesite="lax")
    response.delete_cookie(CSRF_COOKIE, path="/", secure=settings.cookie_secure, samesite="lax")


def require_csrf(request: Request) -> None:
    if request.method in SAFE_METHODS:
        return
    cookie = request.cookies.get(CSRF_COOKIE)
    header = request.headers.get(CSRF_HEADER)
    if not cookie or not header or not hmac.compare_digest(cookie, header):
        raise HTTPException(status_code=403, detail="CSRF check failed")
