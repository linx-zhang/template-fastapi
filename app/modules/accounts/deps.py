from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.database import get_session
from app.core.security import SESSION_COOKIE, read_session, require_csrf

from .models import User
from .services import get_user

Session = Annotated[AsyncSession, Depends(get_session)]


async def current_user(request: Request, session: Session) -> User:
    require_csrf(request)
    settings = Settings()
    user_id = await read_session(
        request.app.state.sessions_store, settings, request.cookies.get(SESSION_COOKIE)
    )
    if user_id is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    user = await get_user(session, user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="Authentication required")
    return user


CurrentUser = Annotated[User, Depends(current_user)]
