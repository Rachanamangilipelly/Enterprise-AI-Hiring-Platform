"""Secure file storage abstraction (Local dev + AWS S3) with PDF magic-byte validation."""

import uuid
from pathlib import Path
from typing import Protocol

from app.core.config import get_settings
from app.core.exceptions import AppError

PDF_MAGIC_BYTES = b"%PDF-"


class StorageProvider(Protocol):
    """Contract for saving, reading, and deleting tenant artifacts."""

    async def save(self, key: str, data: bytes, content_type: str = "application/pdf") -> str: ...
    async def read(self, key: str) -> bytes: ...
    async def delete(self, key: str) -> None: ...


class LocalStorageProvider:
    """Filesystem storage scoped inside local_storage_path."""

    def __init__(self, base_path: str) -> None:
        self.base_dir = Path(base_path).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _safe_path(self, key: str) -> Path:
        target = (self.base_dir / key).resolve()
        if self.base_dir not in target.parents and target != self.base_dir:
            raise AppError("Invalid storage path", status_code=400)
        return target

    async def save(self, key: str, data: bytes, content_type: str = "application/pdf") -> str:
        path = self._safe_path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return key

    async def read(self, key: str) -> bytes:
        path = self._safe_path(key)
        if not path.exists():
            raise AppError("Stored file not found", status_code=404)
        return path.read_bytes()

    async def delete(self, key: str) -> None:
        path = self._safe_path(key)
        if path.exists():
            path.unlink()


class S3StorageProvider:
    """AWS S3 storage adapter (requires boto3 and AWS credentials in production)."""

    def __init__(self, bucket: str, region: str) -> None:
        self.bucket = bucket
        self.region = region

    def _client(self):
        import boto3  # type: ignore[import-not-found]

        return boto3.client("s3", region_name=self.region)

    async def save(self, key: str, data: bytes, content_type: str = "application/pdf") -> str:
        self._client().put_object(Bucket=self.bucket, Key=key, Body=data, ContentType=content_type)
        return key

    async def read(self, key: str) -> bytes:
        resp = self._client().get_object(Bucket=self.bucket, Key=key)
        return resp["Body"].read()

    async def delete(self, key: str) -> None:
        self._client().delete_object(Bucket=self.bucket, Key=key)


def get_storage_provider() -> StorageProvider:
    """Instantiate configured storage backend."""
    settings = get_settings()
    if settings.storage_backend == "s3":
        return S3StorageProvider(bucket=settings.s3_bucket, region=settings.aws_region)
    return LocalStorageProvider(base_path=settings.local_storage_path)


def validate_pdf_upload(filename: str | None, data: bytes, max_bytes: int) -> None:
    """Validate PDF extension, size limit, and real %PDF- magic bytes."""
    if not filename or not filename.lower().endswith(".pdf"):
        raise AppError("Only .pdf files are supported", status_code=400)
    if len(data) == 0:
        raise AppError("Uploaded file is empty", status_code=400)
    if len(data) > max_bytes:
        raise AppError(f"File exceeds maximum size of {max_bytes} bytes", status_code=413)
    if not data.startswith(PDF_MAGIC_BYTES):
        raise AppError("Invalid file signature: expected PDF header", status_code=400)


def build_tenant_storage_key(company_id: str, folder: str, extension: str = "pdf") -> str:
    """Generate a random UUID storage key scoped under the tenant company_id."""
    return f"{company_id}/{folder}/{uuid.uuid4()}.{extension}"
