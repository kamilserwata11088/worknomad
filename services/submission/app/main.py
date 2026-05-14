import logging
import uuid
from datetime import datetime
from uuid import UUID

import httpx
from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.deps import current_user, require_admin
from app.models import Submission
from app.schemas import SubmissionAdminOut, SubmissionCreate, SubmissionOut
from app.storage import get_minio_client, get_object_stream, put_bytes

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

app = FastAPI(title="WorkNomad Submission Service", version="1.0.0")

ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_BYTES = 5 * 1024 * 1024


@app.on_event("startup")
async def ensure_bucket() -> None:
    client = get_minio_client()
    if not client.bucket_exists(settings.minio_bucket):
        client.make_bucket(settings.minio_bucket)


async def classify_remote(*, filename: str, content_type: str, data: bytes) -> dict[str, str | float]:
    url = settings.classification_service_url.rstrip("/") + "/classify"
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            files = {"file": (filename, data, content_type)}
            resp = await client.post(url, files=files)
            resp.raise_for_status()
            return resp.json()
    except httpx.HTTPError as exc:
        logger.exception("Classification service failure")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Classification service unavailable",
        ) from exc


def _extension_for_type(content_type: str) -> str:
    return {
        "image/jpeg": "jpg",
        "image/png": "png",
        "image/webp": "webp",
    }[content_type]


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "submission"}


@app.post("/submissions", response_model=SubmissionOut, status_code=status.HTTP_201_CREATED)
async def create_submission(
    photo: UploadFile = File(...),
    name: str = Form(...),
    age: int = Form(...),
    place_of_living: str = Form(...),
    gender: str = Form(...),
    country_of_origin: str = Form(...),
    description: str | None = Form(None),
    db: AsyncSession = Depends(get_db),
    user: dict[str, str] = Depends(current_user),
) -> Submission:
    if photo.content_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=415, detail="Only JPEG, PNG, or WebP images are allowed")

    raw = await photo.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Empty upload")
    if len(raw) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="Photo exceeds maximum allowed size")

    payload = SubmissionCreate(
        name=name,
        age=age,
        place_of_living=place_of_living,
        gender=gender,
        country_of_origin=country_of_origin,
        description=description,
    )

    user_uuid = UUID(user["id"])
    submission_id = uuid.uuid4()
    ext = _extension_for_type(photo.content_type)
    object_key = f"{user_uuid}/{submission_id}.{ext}"

    put_bytes(object_key=object_key, data=raw, content_type=photo.content_type)

    cls_result = await classify_remote(
        filename=photo.filename or f"upload.{ext}",
        content_type=photo.content_type,
        data=raw,
    )

    submission = Submission(
        id=submission_id,
        user_id=user_uuid,
        name=payload.name,
        age=payload.age,
        place_of_living=payload.place_of_living,
        gender=payload.gender,
        country_of_origin=payload.country_of_origin,
        description=payload.description,
        photo_object_key=object_key,
        photo_content_type=photo.content_type,
        classification_label=str(cls_result["label"]),
        classification_confidence=float(cls_result["confidence"]),
    )
    db.add(submission)
    try:
        await db.commit()
    except Exception as exc:
        await db.rollback()
        logger.exception("Failed to persist submission")
        raise HTTPException(status_code=500, detail="Could not persist submission") from exc
    await db.refresh(submission)
    return submission


@app.get("/submissions", response_model=list[SubmissionOut])
async def list_own_submissions(
    db: AsyncSession = Depends(get_db),
    user: dict[str, str] = Depends(current_user),
) -> list[Submission]:
    uid = UUID(user["id"])
    res = await db.execute(select(Submission).where(Submission.user_id == uid).order_by(Submission.created_at.desc()))
    return list(res.scalars().all())


@app.get("/submissions/{submission_id}", response_model=SubmissionOut)
async def get_own_submission(
    submission_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: dict[str, str] = Depends(current_user),
) -> Submission:
    uid = UUID(user["id"])
    res = await db.execute(select(Submission).where(Submission.id == submission_id, Submission.user_id == uid))
    row = res.scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Submission not found")
    return row


@app.get("/submissions/{submission_id}/photo")
async def stream_own_photo(
    submission_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: dict[str, str] = Depends(current_user),
) -> StreamingResponse:
    uid = UUID(user["id"])
    res = await db.execute(select(Submission).where(Submission.id == submission_id, Submission.user_id == uid))
    row = res.scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Submission not found")
    return _stream_photo(row)


@app.get("/admin/submissions", response_model=list[SubmissionAdminOut])
async def admin_list_submissions(
    db: AsyncSession = Depends(get_db),
    _: dict[str, str] = Depends(require_admin),
    age_min: int | None = Query(default=None, ge=1, le=120),
    age_max: int | None = Query(default=None, ge=1, le=120),
    gender: str | None = Query(default=None, max_length=64),
    place_of_living: str | None = Query(default=None, max_length=256),
    country_of_origin: str | None = Query(default=None, max_length=128),
    created_after: str | None = Query(default=None, description="ISO8601 timestamp filter"),
    created_before: str | None = Query(default=None, description="ISO8601 timestamp filter"),
) -> list[Submission]:
    stmt: Select[tuple[Submission]] = select(Submission).order_by(Submission.created_at.desc())
    if age_min is not None:
        stmt = stmt.where(Submission.age >= age_min)
    if age_max is not None:
        stmt = stmt.where(Submission.age <= age_max)
    if gender:
        stmt = stmt.where(func.lower(Submission.gender) == gender.lower())
    if place_of_living:
        stmt = stmt.where(Submission.place_of_living.ilike(f"%{place_of_living}%"))
    if country_of_origin:
        stmt = stmt.where(Submission.country_of_origin.ilike(f"%{country_of_origin}%"))
    if created_after:
        try:
            ts = datetime.fromisoformat(created_after.replace("Z", "+00:00"))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="created_after must be ISO8601") from exc
        stmt = stmt.where(Submission.created_at >= ts)
    if created_before:
        try:
            ts = datetime.fromisoformat(created_before.replace("Z", "+00:00"))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="created_before must be ISO8601") from exc
        stmt = stmt.where(Submission.created_at <= ts)

    res = await db.execute(stmt)
    return list(res.scalars().all())


@app.get("/admin/submissions/{submission_id}/photo")
async def admin_stream_photo(
    submission_id: UUID,
    db: AsyncSession = Depends(get_db),
    _: dict[str, str] = Depends(require_admin),
) -> StreamingResponse:
    res = await db.execute(select(Submission).where(Submission.id == submission_id))
    row = res.scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Submission not found")
    return _stream_photo(row)


def _stream_photo(row: Submission) -> StreamingResponse:
    obj = get_object_stream(object_key=row.photo_object_key)

    def iterator():
        try:
            for chunk in obj.stream(1024 * 1024):
                yield chunk
        finally:
            obj.close()
            obj.release_conn()

    headers = {"Cache-Control": "private, max-age=300"}
    return StreamingResponse(iterator(), media_type=row.photo_content_type, headers=headers)
