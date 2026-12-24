from uuid import uuid4

import pytest
from sqlalchemy.exc import DBAPIError

from app.modules.notes.services import create_note


async def test_create_list_update_and_delete(client, sessions):
    created = await client.post("/api/v1/notes", json={"title": "  first  "})
    assert created.status_code == 201
    note = created.json()
    assert note["title"] == "first"
    assert note["created_at"] and note["updated_at"]

    listed = await client.get("/api/v1/notes")
    assert listed.status_code == 200
    assert listed.json()["total"] >= 1
    assert (await client.get(f"/api/v1/notes/{note['id']}")).json()["id"] == note["id"]

    patched = await client.patch(f"/api/v1/notes/{note['id']}", json={"title": "second"})
    assert patched.status_code == 200
    assert patched.json()["title"] == "second"

    deleted = await client.delete(f"/api/v1/notes/{note['id']}")
    assert deleted.status_code == 204
    missing = await client.get(f"/api/v1/notes/{note['id']}")
    assert missing.status_code == 404
    assert missing.json()["code"] == "not_found"
    assert missing.json()["message"] == "Note not found"
    assert missing.json()["request_id"]


async def test_invalid_and_missing(client, sessions):
    invalid = await client.post("/api/v1/notes", json={"title": " "})
    assert invalid.status_code == 422
    body = invalid.json()
    assert body["code"] == "validation_error"
    assert body["message"]
    assert "title" in body["errors"]

    missing = await client.get(f"/api/v1/notes/{uuid4()}")
    assert missing.status_code == 404
    assert missing.json()["code"] == "not_found"


async def test_transaction_recovers_after_database_rejection(sessions):
    async with sessions() as session:
        with pytest.raises(DBAPIError):
            await create_note(session, "x" * 121)
        assert (await create_note(session, "valid")).id
