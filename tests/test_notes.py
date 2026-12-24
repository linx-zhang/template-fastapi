from uuid import uuid4

import pytest
from sqlalchemy.exc import DBAPIError

from app.modules.accounts.services import create_user
from app.modules.notes.services import create_note


async def test_notes_require_authentication(client, sessions):
    response = await client.get("/api/v1/notes")
    assert response.status_code == 401
    assert response.json()["code"] == "unauthenticated"


async def test_create_list_update_and_delete(auth_client, sessions):
    created = await auth_client.post("/api/v1/notes", json={"title": "  first  "})
    assert created.status_code == 201
    note = created.json()
    assert note["title"] == "first"
    assert note["slug"] == "first"
    assert note["created_at"] and note["updated_at"]

    listed = await auth_client.get("/api/v1/notes")
    assert listed.status_code == 200
    assert listed.json()["total"] >= 1
    assert (await auth_client.get(f"/api/v1/notes/{note['id']}")).json()["id"] == note["id"]

    patched = await auth_client.patch(f"/api/v1/notes/{note['id']}", json={"title": "second"})
    assert patched.status_code == 200
    assert patched.json()["title"] == "second"

    deleted = await auth_client.delete(f"/api/v1/notes/{note['id']}")
    assert deleted.status_code == 204
    missing = await auth_client.get(f"/api/v1/notes/{note['id']}")
    assert missing.status_code == 404
    assert missing.json()["code"] == "not_found"
    assert missing.json()["message"] == "Note not found"
    assert missing.json()["request_id"]


async def test_soft_deleted_slug_can_be_reused(auth_client, sessions):
    first = await auth_client.post("/api/v1/notes", json={"title": "Same", "slug": "same"})
    assert first.status_code == 201
    duplicate = await auth_client.post("/api/v1/notes", json={"title": "Other", "slug": "same"})
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "conflict"
    assert (await auth_client.delete(f"/api/v1/notes/{first.json()['id']}")).status_code == 204
    reused = await auth_client.post("/api/v1/notes", json={"title": "Same again", "slug": "same"})
    assert reused.status_code == 201


async def test_invalid_and_missing(auth_client, sessions):
    invalid = await auth_client.post("/api/v1/notes", json={"title": " "})
    assert invalid.status_code == 422
    body = invalid.json()
    assert body["code"] == "validation_error"
    assert body["message"]
    assert "title" in body["errors"]

    missing = await auth_client.get(f"/api/v1/notes/{uuid4()}")
    assert missing.status_code == 404
    assert missing.json()["code"] == "not_found"


async def test_transaction_recovers_after_database_rejection(sessions):
    async with sessions() as session:
        user = await create_user(session, "owner", "correct-horse")
        owner_id = user.id
        with pytest.raises(DBAPIError):
            await create_note(session, owner_id, "x" * 121)
        assert (await create_note(session, owner_id, "valid")).id


async def test_openapi_documents_error_response(client):
    schema = (await client.get("/openapi.json")).json()
    assert "ErrorResponse" in schema["components"]["schemas"]
    assert schema["paths"]["/api/v1/notes"]["get"]["responses"]["422"]["content"][
        "application/json"
    ]["schema"]["$ref"].endswith("ErrorResponse")


async def test_cors_allows_configured_origin(client):
    allowed = await client.options(
        "/api/v1/notes",
        headers={
            "Origin": "http://127.0.0.1:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert allowed.headers.get("access-control-allow-origin") == "http://127.0.0.1:5173"
    denied = await client.options(
        "/api/v1/notes",
        headers={
            "Origin": "http://evil.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert "access-control-allow-origin" not in denied.headers
