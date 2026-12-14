from pathlib import Path

from app.core.config import get_settings


class LocalDiskStorage:
    def __init__(self, base_dir: str | None = None) -> None:
        settings = get_settings()
        self.base_path = Path(base_dir or settings.local_storage_dir).resolve()
        self.base_path.mkdir(parents=True, exist_ok=True)

    def _safe_path(self, key: str) -> Path:
        target = (self.base_path / key).resolve()
        if self.base_path not in target.parents and target != self.base_path:
            raise ValueError("Invalid storage key path")
        return target

    async def save(self, key: str, content: bytes, content_type: str) -> str:
        target = self._safe_path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        return key

    async def read(self, key: str) -> bytes:
        target = self._safe_path(key)
        return target.read_bytes()

    async def delete(self, key: str) -> None:
        target = self._safe_path(key)
        if target.exists():
            target.unlink()
