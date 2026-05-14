from io import BytesIO

from minio import Minio
from minio.error import S3Error

from app.config import settings

_client: Minio | None = None


def get_minio_client() -> Minio:
    global _client  # noqa: PLW0603
    if _client is None:
        _client = Minio(
            settings.minio_endpoint,
            access_key=settings.minio_access_key,
            secret_key=settings.minio_secret_key,
            secure=settings.minio_secure,
        )
    return _client


def put_bytes(*, object_key: str, data: bytes, content_type: str) -> None:
    client = get_minio_client()
    try:
        body = BytesIO(data)
        client.put_object(
            settings.minio_bucket,
            object_key,
            body,
            length=len(data),
            content_type=content_type,
        )
    except S3Error as exc:
        raise RuntimeError("Object storage upload failed") from exc


def get_object_stream(*, object_key: str):
    client = get_minio_client()
    return client.get_object(settings.minio_bucket, object_key)
