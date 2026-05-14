"""Image classification heuristic (demo-safe, no external ML)."""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO

from PIL import Image, ImageStat


@dataclass(frozen=True)
class ClassificationResult:
    label: str
    confidence: float


def _brightness(img: Image.Image) -> float:
    gray = img.convert("L")
    stat = ImageStat.Stat(gray)
    return float(stat.mean[0]) / 255.0


def classify_image_bytes(data: bytes) -> ClassificationResult:
    """Return a lightweight pseudo-classification based on geometry and luminance."""
    with Image.open(BytesIO(data)) as img:
        img = img.convert("RGB")
        w, h = img.size
        aspect = w / max(h, 1)
        bright = _brightness(img)

    # Rules are intentionally simple and explainable for the assessment demo.
    if aspect >= 1.4:
        base = "landscape_scene"
        conf = 0.62 + min(0.25, (aspect - 1.4) * 0.2)
    elif aspect <= 0.75:
        base = "portrait_or_tall_subject"
        conf = 0.60 + min(0.3, (0.75 - aspect) * 0.25)
    else:
        base = "balanced_composition"
        conf = 0.55

    if bright > 0.72:
        base = f"{base}_bright"
        conf = min(0.92, conf + 0.08)
    elif bright < 0.28:
        base = f"{base}_low_light"
        conf = min(0.9, conf + 0.05)

    return ClassificationResult(label=base, confidence=round(min(0.95, conf), 3))
