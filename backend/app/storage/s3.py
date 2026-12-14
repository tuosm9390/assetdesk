import asyncio
from typing import Any

import boto3


class S3CompatibleStorage:
    """AWS S3 / Cloudflare R2 / Supabase Storage(S3) 호환 비동기 래퍼 구현체.

    boto3는 동기 I/O 라이브러리이므로 asyncio.to_thread()로 워커 스레드에서 실행해
    FastAPI 메인 이벤트 루프 블로킹을 방지합니다.
    """

    def __init__(
        self,
        *,
        bucket_name: str,
        endpoint_url: str | None = None,
        access_key_id: str | None = None,
        secret_access_key: str | None = None,
        region_name: str = "auto",
        client: Any = None,
    ) -> None:
        if not bucket_name:
            raise ValueError("S3_BUCKET_NAME must be configured when STORAGE_BACKEND=s3")
        self.bucket_name = bucket_name
        self._client = client or boto3.client(
            "s3",
            endpoint_url=endpoint_url or None,
            aws_access_key_id=access_key_id or None,
            aws_secret_access_key=secret_access_key or None,
            region_name=region_name,
        )

    async def save(self, key: str, content: bytes, content_type: str) -> str:
        await asyncio.to_thread(
            self._client.put_object,
            Bucket=self.bucket_name,
            Key=key,
            Body=content,
            ContentType=content_type,
        )
        return key

    async def read(self, key: str) -> bytes:
        def _get() -> bytes:
            obj = self._client.get_object(Bucket=self.bucket_name, Key=key)
            return obj["Body"].read()

        return await asyncio.to_thread(_get)

    async def delete(self, key: str) -> None:
        await asyncio.to_thread(
            self._client.delete_object,
            Bucket=self.bucket_name,
            Key=key,
        )
