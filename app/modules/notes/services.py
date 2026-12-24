from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import Note
from .schemas import NoteUpdate


def _alive():
    return select(Note).where(Note.deleted_at.is_(None))


async def list_notes(session: AsyncSession, *, limit: int, offset: int) -> tuple[list[Note], int]:
    query = _alive()
    total = await session.scalar(select(func.count()).select_from(query.subquery()))
    rows = await session.scalars(query.order_by(Note.created_at.desc()).limit(limit).offset(offset))
    return list(rows), total or 0


async def get_note(session: AsyncSession, note_id: UUID) -> Note | None:
    return await session.scalar(_alive().where(Note.id == note_id))


async def _commit(session: AsyncSession) -> None:
    try:
        await session.commit()
    except Exception:
        await session.rollback()
        raise


async def create_note(session: AsyncSession, title: str) -> Note:
    note = Note(title=title)
    session.add(note)
    await _commit(session)
    await session.refresh(note)
    return note


async def update_note(session: AsyncSession, note: Note, payload: NoteUpdate) -> Note:
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(note, field, value)
    await _commit(session)
    await session.refresh(note)
    return note


async def delete_note(session: AsyncSession, note: Note) -> None:
    note.deleted_at = datetime.now(UTC)
    await _commit(session)
