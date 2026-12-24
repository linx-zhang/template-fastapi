from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response

from app.core import storage
from app.core.config import Settings
from app.modules.accounts.deps import CurrentUser, Session

from . import services
from .schemas import (
    AssetCreate,
    AssetPage,
    AssetRead,
    DownloadUrl,
    PartUrlRequest,
    StorageUsage,
    UploadPlan,
)

router = APIRouter(prefix="/assets", tags=["assets"])


async def _asset_or_404(session, user, asset_id: UUID):
    asset = await services.get_asset(session, user.id, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found")
    return asset


@router.get("/usage", response_model=StorageUsage)
async def usage(session: Session, user: CurrentUser):
    settings = Settings()
    used = await services.used_bytes(session, user.id)
    quota = services.quota_for(user, settings)
    return StorageUsage(used_bytes=used, quota_bytes=quota, remaining_bytes=max(quota - used, 0))


@router.get("", response_model=AssetPage)
async def list_assets(
    session: Session,
    user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    items, total = await services.list_assets(session, user.id, limit=limit, offset=offset)
    return AssetPage(items=items, total=total, limit=limit, offset=offset)


@router.post("", status_code=201, response_model=UploadPlan)
async def create_upload(payload: AssetCreate, session: Session, user: CurrentUser):
    try:
        asset, settings = await services.create_upload(
            session, user, payload.filename, payload.content_type, payload.size
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except OverflowError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if asset.upload_id:
        count = services.part_count(asset.size, asset.part_size)
        return UploadPlan(
            asset=asset,
            mode="multipart",
            part_size=asset.part_size,
            part_count=count,
            expires_in=settings.storage_presign_expires,
        )
    return UploadPlan(
        asset=asset,
        mode="put",
        upload_url=storage.presign_put(settings, asset.key, asset.content_type, asset.size),
        headers={"Content-Type": asset.content_type},
        expires_in=settings.storage_presign_expires,
    )


@router.post("/{asset_id}/part-url")
async def part_url(asset_id: UUID, payload: PartUrlRequest, session: Session, user: CurrentUser):
    asset = await _asset_or_404(session, user, asset_id)
    if asset.status != "pending" or not asset.upload_id or not asset.part_size:
        raise HTTPException(status_code=409, detail="Asset is not a pending multipart upload")
    count = services.part_count(asset.size, asset.part_size)
    if payload.part_number > count:
        raise HTTPException(status_code=422, detail="part_number is out of range")
    expected = services.expected_part_size(asset.size, asset.part_size, payload.part_number, count)
    if payload.size != expected:
        raise HTTPException(status_code=422, detail="part size does not match declared upload")
    settings = Settings()
    return {
        "part_number": payload.part_number,
        "upload_url": storage.presign_part(
            settings, asset.key, asset.upload_id, payload.part_number, payload.size
        ),
        "method": "PUT",
        "expires_in": settings.storage_presign_expires,
    }


@router.post("/{asset_id}/complete", response_model=AssetRead)
async def complete(asset_id: UUID, session: Session, user: CurrentUser):
    asset = await _asset_or_404(session, user, asset_id)
    try:
        return await services.complete_upload(session, asset)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/{asset_id}/download-url", response_model=DownloadUrl)
async def download_url(asset_id: UUID, session: Session, user: CurrentUser):
    asset = await _asset_or_404(session, user, asset_id)
    if asset.status not in {"uploaded", "attached"}:
        raise HTTPException(status_code=404, detail="Asset not found")
    settings = Settings()
    return DownloadUrl(
        id=asset.id,
        filename=asset.filename,
        url=storage.presign_get(settings, asset.key, asset.filename),
        expires_in=settings.storage_presign_expires,
    )


@router.delete("/{asset_id}", status_code=204)
async def delete_asset(asset_id: UUID, session: Session, user: CurrentUser):
    asset = await _asset_or_404(session, user, asset_id)
    try:
        await services.delete_asset(session, asset)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return Response(status_code=204)
