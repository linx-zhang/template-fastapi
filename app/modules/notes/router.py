from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session

from . import services
from .schemas import NoteCreate, NotePage, NoteRead, NoteUpdate

router = APIRouter(prefix="/notes", tags=["notes"])
Session = Annotated[AsyncSession, Depends(get_session)]


async def _note_or_404(session: AsyncSession, note_id: UUID):
    note = await services.get_note(session, note_id)
    if note is None:
        raise HTTPException(status_code=404, detail="Note not found")
    return note


@router.get("", response_model=NotePage)
async def list_notes(
    session: Session,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    items, total = await services.list_notes(session, limit=limit, offset=offset)
    return NotePage(items=items, total=total, limit=limit, offset=offset)


@router.post("", status_code=201, response_model=NoteRead)
async def create(payload: NoteCreate, session: Session):
    return await services.create_note(session, payload.title)


@router.get("/{note_id}", response_model=NoteRead)
async def retrieve(note_id: UUID, session: Session):
    return await _note_or_404(session, note_id)


@router.patch("/{note_id}", response_model=NoteRead)
async def update(note_id: UUID, payload: NoteUpdate, session: Session):
    note = await _note_or_404(session, note_id)
    return await services.update_note(session, note, payload)


@router.delete("/{note_id}", status_code=204)
async def delete(note_id: UUID, session: Session):
    note = await _note_or_404(session, note_id)
    await services.delete_note(session, note)
    return Response(status_code=204)
