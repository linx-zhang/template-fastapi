from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password, verify_password

from .models import User


async def create_user(session: AsyncSession, username: str, password: str) -> User:
    user = User(username=username, password_hash=hash_password(password))
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user


async def get_user(session: AsyncSession, user_id: UUID) -> User | None:
    return await session.scalar(select(User).where(User.id == user_id, User.deleted_at.is_(None)))


async def authenticate(session: AsyncSession, username: str, password: str) -> User | None:
    user = await session.scalar(
        select(User).where(
            User.username == username, User.deleted_at.is_(None), User.is_active.is_(True)
        )
    )
    if user is None or not verify_password(password, user.password_hash):
        return None
    return user
