from uuid import uuid4

import pytest
from sqlalchemy.exc import DBAPIError

from app.modules.notes.services import create_note


async def test_create_and_read(client, sessions):
    response = await client.post("/api/v1/notes", json={"title": "  first  "})
    assert response.status_code == 201
    note = response.json()
    assert note["title"] == "first"
    assert (await client.get(f"/api/v1/notes/{note['id']}")).json() == note


async def test_invalid_and_missing(client, sessions):
    assert (await client.post("/api/v1/notes", json={"title": " "})).status_code == 422
    assert (await client.get(f"/api/v1/notes/{uuid4()}")).status_code == 404


async def test_transaction_recovers_after_database_rejection(sessions):
    async with sessions() as session:
        with pytest.raises(DBAPIError):
            await create_note(session, "x" * 121)
        assert (await create_note(session, "valid")).id
