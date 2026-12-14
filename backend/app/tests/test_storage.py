import io
from pathlib import Path
from typing import Any

import pytest

from app.storage.local import LocalDiskStorage
from app.storage.s3 import S3CompatibleStorage


class _FakeS3Client:
    def __init__(self) -> None:
        self.objects: dict[tuple[str, str], tuple[bytes, str]] = {}

    def put_object(self, *, Bucket: str, Key: str, Body: bytes, ContentType: str) -> None:
        self.objects[(Bucket, Key)] = (Body, ContentType)

    def get_object(self, *, Bucket: str, Key: str) -> dict[str, Any]:
        body, _ = self.objects[(Bucket, Key)]
        return {"Body": io.BytesIO(body)}

    def delete_object(self, *, Bucket: str, Key: str) -> None:
        self.objects.pop((Bucket, Key), None)


async def test_local_storage_save_read_delete_and_path_traversal_guard(tmp_path: Path) -> None:
    storage = LocalDiskStorage(str(tmp_path))
    key = await storage.save("tickets/1/log.txt", b"hello world", "text/plain")
    assert await storage.read(key) == b"hello world"

    with pytest.raises(ValueError, match="Invalid storage key path"):
        await storage.read("../../etc/passwd")

    await storage.delete(key)
    assert not (tmp_path / key).exists()


async def test_s3_compatible_storage_roundtrip() -> None:
    fake_client = _FakeS3Client()
    storage = S3CompatibleStorage(bucket_name="assetdesk-bucket", client=fake_client)

    key = await storage.save("tickets/42/screen.png", b"\x89PNG", "image/png")
    assert key == "tickets/42/screen.png"
    assert await storage.read(key) == b"\x89PNG"

    await storage.delete(key)
    assert ("assetdesk-bucket", key) not in fake_client.objects
