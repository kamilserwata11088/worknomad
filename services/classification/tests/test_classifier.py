from io import BytesIO

from PIL import Image

from app.classifier import classify_image_bytes


def test_landscape_bias_increases_landscape_label() -> None:
    img = Image.new("RGB", (900, 400), (200, 200, 200))
    buf = BytesIO()
    img.save(buf, format="PNG")
    result = classify_image_bytes(buf.getvalue())
    assert "landscape" in result.label
    assert 0.0 <= result.confidence <= 1.0


def test_portrait_bias() -> None:
    img = Image.new("RGB", (300, 900), (10, 10, 10))
    buf = BytesIO()
    img.save(buf, format="PNG")
    result = classify_image_bytes(buf.getvalue())
    assert "portrait" in result.label
