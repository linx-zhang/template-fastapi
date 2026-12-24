from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from .models import Note, slugify
from .schemas import NoteUpdate


def _alive(owner_id: UUID):
    return select(Note).where(Note.owner_id == owner_id, Note.deleted_at.is_(None))


async def list_notes(
    session: AsyncSession, owner_id: UUID, *, limit: int, offset: int
) -> tuple[list[Note], int]:
    query = _alive(owner_id)
    total = await session.scalar(select(func.count()).select_from(query.subquery()))
    rows = await session.scalars(query.order_by(Note.created_at.desc()).limit(limit).offset(offset))
    return list(rows), total or 0


async def get_note(session: AsyncSession, owner_id: UUID, note_id: UUID) -> Note | None:
    return await session.scalar(_alive(owner_id).where(Note.id == note_id))


async def _commit(session: AsyncSession) -> None:
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise
    except Exception:
        await session.rollback()
        raise


async def create_note(
    session: AsyncSession, owner_id: UUID, title: str, slug: str | None = None
) -> Note:
    note = Note(owner_id=owner_id, title=title, slug=slugify(slug or title))
    session.add(note)
    try:
        await _commit(session)
    except IntegrityError as exc:
        raise FileExistsError("slug already exists") from exc
    await session.refresh(note)
    return note


async def update_note(session: AsyncSession, note: Note, payload: NoteUpdate) -> Note:
    data = payload.model_dump(exclude_unset=True)
    if "slug" in data and data["slug"] is not None:
        data["slug"] = slugify(data["slug"])
    for field, value in data.items():
        setattr(note, field, value)
    try:
        await _commit(session)
    except IntegrityError as exc:
        raise FileExistsError("slug already exists") from exc
    await session.refresh(note)
    return note


async def delete_note(session: AsyncSession, note: Note) -> None:
    note.deleted_at = datetime.now(UTC)
    await _commit(session)
