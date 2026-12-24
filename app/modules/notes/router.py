from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response

from app.modules.accounts.deps import CurrentUser, Session

from . import services
from .schemas import NoteCreate, NotePage, NoteRead, NoteUpdate

router = APIRouter(prefix="/notes", tags=["notes"])


async def _note_or_404(session, user, note_id: UUID):
    note = await services.get_note(session, user.id, note_id)
    if note is None:
        raise HTTPException(status_code=404, detail="Note not found")
    return note


@router.get("", response_model=NotePage)
async def list_notes(
    session: Session,
    user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    items, total = await services.list_notes(session, user.id, limit=limit, offset=offset)
    return NotePage(items=items, total=total, limit=limit, offset=offset)


@router.post("", status_code=201, response_model=NoteRead)
async def create(payload: NoteCreate, session: Session, user: CurrentUser):
    try:
        return await services.create_note(session, user.id, payload.title, payload.slug)
    except FileExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/{note_id}", response_model=NoteRead)
async def retrieve(note_id: UUID, session: Session, user: CurrentUser):
    return await _note_or_404(session, user, note_id)


@router.patch("/{note_id}", response_model=NoteRead)
async def update(note_id: UUID, payload: NoteUpdate, session: Session, user: CurrentUser):
    note = await _note_or_404(session, user, note_id)
    try:
        return await services.update_note(session, note, payload)
    except FileExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.delete("/{note_id}", status_code=204)
async def delete(note_id: UUID, session: Session, user: CurrentUser):
    note = await _note_or_404(session, user, note_id)
    await services.delete_note(session, note)
    return Response(status_code=204)
