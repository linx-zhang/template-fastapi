from uuid import UUID

import httpx

from app.modules.accounts.models import User
from app.modules.assets.services import get_asset, mark_attached


async def test_presigned_upload_updates_usage(auth_client, sessions):
    body = b"hello storage"
    created = await auth_client.post(
        "/api/v1/assets",
        json={"filename": "hello.txt", "content_type": "text/plain", "size": len(body)},
    )
    assert created.status_code == 201
    plan = created.json()
    assert plan["mode"] == "put"
    async with httpx.AsyncClient() as storage:
        uploaded = await storage.put(
            plan["upload_url"], content=body, headers=plan["headers"], timeout=10
        )
    assert uploaded.status_code in {200, 204}

    completed = await auth_client.post(f"/api/v1/assets/{plan['asset']['id']}/complete")
    assert completed.status_code == 200
    assert completed.json()["status"] == "uploaded"

    usage = await auth_client.get("/api/v1/assets/usage")
    assert usage.status_code == 200
    assert usage.json()["used_bytes"] >= len(body)

    download = await auth_client.get(f"/api/v1/assets/{plan['asset']['id']}/download-url")
    assert download.status_code == 200
    async with httpx.AsyncClient() as storage:
        fetched = await storage.get(download.json()["url"], timeout=10)
    assert fetched.content == body

    deleted = await auth_client.delete(f"/api/v1/assets/{plan['asset']['id']}")
    assert deleted.status_code == 204
    after = await auth_client.get("/api/v1/assets/usage")
    assert after.json()["used_bytes"] == usage.json()["used_bytes"] - len(body)


async def test_attached_asset_cannot_be_deleted(auth_client, sessions):
    body = b"keep me"
    created = await auth_client.post(
        "/api/v1/assets",
        json={"filename": "keep.txt", "content_type": "text/plain", "size": len(body)},
    )
    plan = created.json()
    async with httpx.AsyncClient() as storage:
        uploaded = await storage.put(
            plan["upload_url"], content=body, headers=plan["headers"], timeout=10
        )
    assert uploaded.status_code in {200, 204}
    completed = await auth_client.post(f"/api/v1/assets/{plan['asset']['id']}/complete")
    assert completed.status_code == 200

    async with sessions() as session:
        asset = await get_asset(session, auth_client.user_id, UUID(plan["asset"]["id"]))
        await mark_attached(session, asset)

    blocked = await auth_client.delete(f"/api/v1/assets/{plan['asset']['id']}")
    assert blocked.status_code == 409
    assert blocked.json()["code"] == "conflict"


async def test_quota_rejects_oversized_reservation(auth_client, sessions):
    async with sessions() as session:
        user = await session.get(User, auth_client.user_id)
        user.storage_quota_bytes = 4
        await session.commit()

    rejected = await auth_client.post(
        "/api/v1/assets",
        json={"filename": "big.txt", "content_type": "text/plain", "size": 5},
    )
    assert rejected.status_code == 409
    assert rejected.json()["code"] == "conflict"
