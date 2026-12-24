from fastapi import APIRouter, HTTPException, Request, Response

from app.core.config import Settings
from app.core.security import (
    CSRF_COOKIE,
    SESSION_COOKIE,
    clear_auth_cookies,
    create_session,
    delete_session,
    new_csrf_token,
    require_csrf,
    set_auth_cookies,
)

from .deps import CurrentUser, Session
from .schemas import CsrfResponse, LoginRequest, UserRead
from .services import authenticate

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/csrf", response_model=CsrfResponse)
async def csrf(request: Request, response: Response):
    token = request.cookies.get(CSRF_COOKIE) or new_csrf_token()
    settings = Settings()
    response.set_cookie(
        CSRF_COOKIE,
        token,
        httponly=False,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.session_ttl_seconds,
        path="/",
    )
    return CsrfResponse(csrf_token=token)


@router.post("/login", response_model=UserRead)
async def login(payload: LoginRequest, request: Request, response: Response, session: Session):
    require_csrf(request)
    user = await authenticate(session, payload.username, payload.password)
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid username or password")
    settings = Settings()
    session_id = await create_session(request.app.state.sessions_store, settings, user.id)
    csrf_token = request.cookies.get(CSRF_COOKIE) or new_csrf_token()
    set_auth_cookies(response, settings, session_id, csrf_token)
    return user


@router.post("/logout", status_code=204)
async def logout(request: Request, response: Response, user: CurrentUser):
    settings = Settings()
    await delete_session(
        request.app.state.sessions_store, settings, request.cookies.get(SESSION_COOKIE)
    )
    clear_auth_cookies(response, settings)
    return Response(status_code=204)


@router.get("/me", response_model=UserRead)
async def me(user: CurrentUser):
    return user
