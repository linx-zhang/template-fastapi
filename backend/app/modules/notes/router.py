from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session

from . import services
from .schemas import NoteCreate, NoteRead

router = APIRouter(prefix="/notes", tags=["notes"])
Session = Annotated[AsyncSession, Depends(get_session)]


@router.post("", status_code=201, response_model=NoteRead)
async def create(payload: NoteCreate, session: Session):
    return await services.create_note(session, payload.title)


@router.get("/{note_id}", response_model=NoteRead)
async def retrieve(note_id: UUID, session: Session):
    note = await services.get_note(session, note_id)
    if note is None:
        raise HTTPException(status_code=404, detail="Note not found")
    return note
