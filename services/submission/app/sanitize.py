import html
import re

_TAG_RE = re.compile(r"<[^>]+>")


def sanitize_metadata_text(value: str, *, max_len: int) -> str:
    """Strip HTML tags and escape entities to reduce XSS risk in stored text."""
    cleaned = _TAG_RE.sub("", value).strip()
    cleaned = html.escape(cleaned, quote=True)
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len]
    return cleaned
