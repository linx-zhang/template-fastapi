import asyncio
import re
from uuid import uuid4

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError

from app.core.config import Settings


def _client(settings: Settings, endpoint: str):
    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key.get_secret_value(),
        region_name=settings.s3_region,
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )


def internal_client(settings: Settings):
    return _client(settings, settings.s3_endpoint_url)


def public_client(settings: Settings):
    return _client(settings, settings.public_s3_endpoint)


def safe_filename(filename: str) -> str:
    name = (filename or "file").replace("\\", "/").split("/")[-1].strip()
    name = re.sub(r"[^\w.\-]+", "_", name, flags=re.UNICODE)
    return name or "file"


def make_object_key(owner_id: str, filename: str) -> str:
    return f"uploads/{owner_id}/{uuid4().hex}/{safe_filename(filename)}"


async def run(func, *args, **kwargs):
    return await asyncio.to_thread(func, *args, **kwargs)


def ensure_bucket(settings: Settings) -> None:
    client = internal_client(settings)
    bucket = settings.s3_bucket
    existing = {item["Name"] for item in client.list_buckets().get("Buckets", [])}
    if bucket not in existing:
        client.create_bucket(Bucket=bucket)
    origins = settings.cors_origins or ["http://127.0.0.1:5173"]
    client.put_bucket_cors(
        Bucket=bucket,
        CORSConfiguration={
            "CORSRules": [
                {
                    "AllowedOrigins": origins,
                    "AllowedMethods": ["GET", "PUT", "HEAD"],
                    "AllowedHeaders": ["*"],
                    "ExposeHeaders": ["ETag", "Content-Type", "Content-Length"],
                    "MaxAgeSeconds": 3600,
                }
            ]
        },
    )


def presign_put(settings: Settings, key: str, content_type: str, size: int) -> str:
    return public_client(settings).generate_presigned_url(
        "put_object",
        Params={
            "Bucket": settings.s3_bucket,
            "Key": key,
            "ContentType": content_type,
            "ContentLength": size,
        },
        ExpiresIn=settings.storage_presign_expires,
        HttpMethod="PUT",
    )


def create_multipart(settings: Settings, key: str, content_type: str) -> str:
    response = internal_client(settings).create_multipart_upload(
        Bucket=settings.s3_bucket, Key=key, ContentType=content_type
    )
    return response["UploadId"]


def presign_part(settings: Settings, key: str, upload_id: str, part_number: int, size: int) -> str:
    return public_client(settings).generate_presigned_url(
        "upload_part",
        Params={
            "Bucket": settings.s3_bucket,
            "Key": key,
            "UploadId": upload_id,
            "PartNumber": part_number,
            "ContentLength": size,
        },
        ExpiresIn=settings.storage_presign_expires,
        HttpMethod="PUT",
    )


def list_parts(settings: Settings, key: str, upload_id: str) -> list[dict]:
    client = internal_client(settings)
    parts: list[dict] = []
    marker = None
    while True:
        kwargs = {"Bucket": settings.s3_bucket, "Key": key, "UploadId": upload_id}
        if marker is not None:
            kwargs["PartNumberMarker"] = marker
        response = client.list_parts(**kwargs)
        parts.extend(response.get("Parts") or [])
        if not response.get("IsTruncated"):
            break
        marker = response.get("NextPartNumberMarker")
    return parts


def complete_multipart(settings: Settings, key: str, upload_id: str, parts: list[dict]) -> None:
    internal_client(settings).complete_multipart_upload(
        Bucket=settings.s3_bucket,
        Key=key,
        UploadId=upload_id,
        MultipartUpload={
            "Parts": [
                {"ETag": part["ETag"], "PartNumber": part["PartNumber"]}
                for part in sorted(parts, key=lambda item: item["PartNumber"])
            ]
        },
    )


def abort_multipart(settings: Settings, key: str, upload_id: str) -> None:
    try:
        internal_client(settings).abort_multipart_upload(
            Bucket=settings.s3_bucket, Key=key, UploadId=upload_id
        )
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code")
        if code not in {"NoSuchUpload", "404", "NotFound"}:
            raise


def head_object(settings: Settings, key: str) -> dict:
    return internal_client(settings).head_object(Bucket=settings.s3_bucket, Key=key)


def get_object_bytes(settings: Settings, key: str) -> bytes:
    response = internal_client(settings).get_object(Bucket=settings.s3_bucket, Key=key)
    return response["Body"].read()


def presign_get(settings: Settings, key: str, filename: str) -> str:
    return public_client(settings).generate_presigned_url(
        "get_object",
        Params={
            "Bucket": settings.s3_bucket,
            "Key": key,
            "ResponseContentDisposition": f'attachment; filename="{safe_filename(filename)}"',
        },
        ExpiresIn=settings.storage_presign_expires,
        HttpMethod="GET",
    )


def delete_object(settings: Settings, key: str, upload_id: str | None = None) -> None:
    if upload_id:
        abort_multipart(settings, key, upload_id)
    internal_client(settings).delete_object(Bucket=settings.s3_bucket, Key=key)


def bucket_ready(settings: Settings) -> None:
    internal_client(settings).head_bucket(Bucket=settings.s3_bucket)
