from functools import lru_cache

from app.core.config import get_settings
from app.storage.base import StorageProvider
from app.storage.local import LocalDiskStorage


@lru_cache
def get_storage_provider() -> StorageProvider:
    settings = get_settings()
    if settings.storage_backend == "local":
        return LocalDiskStorage(settings.local_storage_dir)
    # S3/R2 백엔드는 추후 boto3 활성화 시 교체 (기본 fallback: local)
    return LocalDiskStorage(settings.local_storage_dir)
