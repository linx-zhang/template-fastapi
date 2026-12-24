from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AssetCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filename: str = Field(min_length=1, max_length=255)
    content_type: str = Field(min_length=1, max_length=128)
    size: int = Field(gt=0)


class PartUrlRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    part_number: int = Field(ge=1)
    size: int = Field(gt=0)


class AssetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    filename: str
    content_type: str
    size: int
    status: str
    created_at: datetime
    uploaded_at: datetime | None


class AssetPage(BaseModel):
    items: list[AssetRead]
    total: int
    limit: int
    offset: int


class UploadPlan(BaseModel):
    asset: AssetRead
    mode: str
    upload_url: str | None = None
    method: str = "PUT"
    headers: dict[str, str] = {}
    part_size: int | None = None
    part_count: int | None = None
    expires_in: int


class DownloadUrl(BaseModel):
    id: UUID
    filename: str
    url: str
    expires_in: int


class StorageUsage(BaseModel):
    used_bytes: int
    quota_bytes: int
    remaining_bytes: int
