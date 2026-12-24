from datetime import UTC, datetime, timedelta
from uuid import UUID

from botocore.exceptions import ClientError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import storage
from app.core.config import Settings
from app.modules.accounts.models import User

from .models import Asset

ACTIVE_STATUSES = ("pending", "uploaded", "attached")


def quota_for(user: User, settings: Settings) -> int:
    return user.storage_quota_bytes or settings.storage_user_quota_bytes


async def used_bytes(session: AsyncSession, owner_id: UUID) -> int:
    total = await session.scalar(
        select(func.coalesce(func.sum(Asset.size), 0)).where(
            Asset.owner_id == owner_id,
            Asset.deleted_at.is_(None),
            Asset.status.in_(ACTIVE_STATUSES),
        )
    )
    return int(total or 0)


def validate_upload(settings: Settings, content_type: str, size: int) -> None:
    if content_type not in settings.allowed_content_types:
        raise ValueError("content type is not allowed")
    if size > settings.storage_max_file_bytes:
        raise ValueError("file exceeds max size")


def part_count(size: int, part_size: int) -> int:
    return (size + part_size - 1) // part_size


def expected_part_size(total: int, part_size: int, part_number: int, count: int) -> int:
    if part_number < count:
        return part_size
    return total - part_size * (count - 1)


async def get_asset(session: AsyncSession, owner_id: UUID, asset_id: UUID) -> Asset | None:
    return await session.scalar(
        select(Asset).where(
            Asset.id == asset_id, Asset.owner_id == owner_id, Asset.deleted_at.is_(None)
        )
    )


async def list_assets(
    session: AsyncSession, owner_id: UUID, *, limit: int, offset: int
) -> tuple[list[Asset], int]:
    query = select(Asset).where(Asset.owner_id == owner_id, Asset.deleted_at.is_(None))
    total = await session.scalar(select(func.count()).select_from(query.subquery()))
    rows = await session.scalars(
        query.order_by(Asset.created_at.desc()).limit(limit).offset(offset)
    )
    return list(rows), total or 0


async def create_upload(
    session: AsyncSession, user: User, filename: str, content_type: str, size: int
):
    settings = Settings()
    validate_upload(settings, content_type, size)
    locked = await session.scalar(select(User).where(User.id == user.id).with_for_update())
    used = await used_bytes(session, user.id)
    if used + size > quota_for(locked or user, settings):
        raise OverflowError("storage quota exceeded")
    multipart = size > settings.storage_multipart_threshold
    asset = Asset(
        owner_id=user.id,
        key=storage.make_object_key(str(user.id), filename),
        filename=storage.safe_filename(filename),
        content_type=content_type,
        size=size,
        status="pending",
        part_size=settings.storage_part_size if multipart else None,
    )
    session.add(asset)
    await session.flush()
    if multipart:
        asset.upload_id = await storage.run(
            storage.create_multipart, settings, asset.key, content_type
        )
    await session.commit()
    await session.refresh(asset)
    return asset, settings


async def complete_upload(session: AsyncSession, asset: Asset) -> Asset:
    settings = Settings()
    if asset.status != "pending":
        raise ValueError("asset is not pending")
    if asset.upload_id:
        parts = await storage.run(storage.list_parts, settings, asset.key, asset.upload_id)
        count = part_count(asset.size, asset.part_size or settings.storage_part_size)
        parts = sorted(parts, key=lambda item: item["PartNumber"])
        if len(parts) != count:
            raise FileNotFoundError("multipart upload is incomplete")
        for index, part in enumerate(parts, start=1):
            expected = expected_part_size(asset.size, asset.part_size, index, count)
            if part["PartNumber"] != index or int(part.get("Size") or 0) != expected:
                raise ValueError("multipart part size does not match declared upload")
        await storage.run(storage.complete_multipart, settings, asset.key, asset.upload_id, parts)
        asset.upload_id = None
    try:
        head = await storage.run(storage.head_object, settings, asset.key)
    except ClientError as exc:
        raise FileNotFoundError("object not found in storage") from exc
    actual_size = int(head.get("ContentLength") or 0)
    actual_type = head.get("ContentType") or asset.content_type
    if actual_size != asset.size or actual_type != asset.content_type:
        await abandon(session, asset)
        raise ValueError("uploaded object does not match declared size or type")
    asset.status = "uploaded"
    asset.uploaded_at = datetime.now(UTC)
    await session.commit()
    await session.refresh(asset)
    return asset


async def abandon(session: AsyncSession, asset: Asset) -> None:
    settings = Settings()
    await storage.run(storage.delete_object, settings, asset.key, asset.upload_id)
    asset.status = "abandoned"
    asset.deleted_at = datetime.now(UTC)
    asset.object_deleted_at = datetime.now(UTC)
    asset.upload_id = None
    await session.commit()


async def mark_attached(session: AsyncSession, asset: Asset) -> Asset:
    if asset.status not in {"uploaded", "attached"}:
        raise ValueError("asset is not uploaded")
    asset.status = "attached"
    await session.commit()
    await session.refresh(asset)
    return asset


async def release_attachment(session: AsyncSession, asset: Asset) -> Asset:
    if asset.status == "attached":
        asset.status = "uploaded"
        await session.commit()
        await session.refresh(asset)
    return asset


async def delete_asset(session: AsyncSession, asset: Asset) -> None:
    if asset.status == "attached":
        raise ValueError("asset is attached")
    await abandon(session, asset)


async def cleanup_assets(session: AsyncSession) -> dict[str, int]:
    settings = Settings()
    now = datetime.now(UTC)
    pending_before = now - timedelta(seconds=settings.storage_presign_expires * 2)
    abandoned = 0
    rows = await session.scalars(
        select(Asset).where(
            Asset.status == "pending",
            Asset.deleted_at.is_(None),
            Asset.created_at < pending_before,
        )
    )
    for asset in rows:
        await abandon(session, asset)
        abandoned += 1
    return {"abandoned": abandoned}
