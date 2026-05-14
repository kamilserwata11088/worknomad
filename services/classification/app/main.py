import logging
from io import BytesIO

from fastapi import FastAPI, File, HTTPException, UploadFile
from PIL import Image

from app.classifier import classify_image_bytes

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

app = FastAPI(title="WorkNomad Classification Service", version="1.0.0")

MAX_BYTES = 5 * 1024 * 1024
ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}


def _validate_magic(header: bytes) -> None:
    if header.startswith(b"\xff\xd8\xff"):
        return
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return
    raise HTTPException(status_code=400, detail="Unsupported or corrupted image format")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "classification"}


@app.post("/classify")
async def classify(file: UploadFile = File(...)) -> dict[str, str | float]:
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=415, detail="Only JPEG, PNG, or WebP uploads are accepted")

    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty file")
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="File exceeds maximum allowed size")

    _validate_magic(data[:32])

    try:
        with Image.open(BytesIO(data)) as im:
            im.verify()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Image decode failed: %s", exc)
        raise HTTPException(status_code=400, detail="Invalid image payload") from exc

    result = classify_image_bytes(data)
    return {"label": result.label, "confidence": result.confidence}
