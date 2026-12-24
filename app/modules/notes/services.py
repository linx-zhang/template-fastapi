from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from .models import Note


async def create_note(session: AsyncSession, title: str) -> Note:
    async with session.begin():
        note = Note(title=title)
        session.add(note)
    return note


async def get_note(session: AsyncSession, note_id: UUID) -> Note | None:
    return await session.get(Note, note_id)
