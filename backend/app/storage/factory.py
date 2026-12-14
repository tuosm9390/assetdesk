from functools import lru_cache

from app.core.config import get_settings
from app.storage.base import StorageProvider
from app.storage.local import LocalDiskStorage
from app.storage.s3 import S3CompatibleStorage


@lru_cache
def get_storage_provider() -> StorageProvider:
    settings = get_settings()
    if settings.storage_backend.lower() == "s3":
        return S3CompatibleStorage(
            bucket_name=settings.s3_bucket_name,
            endpoint_url=settings.s3_endpoint_url or None,
            access_key_id=settings.s3_access_key_id or None,
            secret_access_key=settings.s3_secret_access_key or None,
            region_name=settings.s3_region,
        )
    return LocalDiskStorage(settings.local_storage_dir)
