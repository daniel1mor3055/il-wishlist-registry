"""Cover bytes, presets, and the guest-arch crop (D64).

Uploads are re-encoded to WebP with no EXIF. A preset id is not a URL.
"""

from __future__ import annotations

import io
from typing import BinaryIO, NamedTuple
from uuid import UUID

from PIL import Image, ImageOps, UnidentifiedImageError
from pillow_heif import register_heif_opener
from sqlalchemy import select
from sqlalchemy.orm import Session, undefer

from app.registry.models import Registry, RegistryCover
from app.registry.schemas import CoverView

register_heif_opener()

MAX_COVER_BYTES = 10 * 1024 * 1024
# Read from the header before decoding: 10 MB of PNG can claim gigabytes of pixels.
# Above 50 MP phone sensors (8160x6144), below 108 MP modes.
MAX_COVER_PIXELS = 64_000_000
_MAX_EDGE = 2400
_ALLOWED_FORMATS = frozenset({"JPEG", "PNG", "WEBP", "HEIF", "HEIC"})


class CoverRejectedError(Exception):
    def __init__(self, code: str, status_code: int) -> None:
        super().__init__(code)
        self.code = code
        self.status_code = status_code


class EncodedCover(NamedTuple):
    data: bytes
    mime: str
    width: int
    height: int


def ingest_cover(stream: BinaryIO) -> EncodedCover:
    stream.seek(0)
    raw = stream.read(MAX_COVER_BYTES + 1)
    if len(raw) > MAX_COVER_BYTES:
        raise CoverRejectedError("cover_too_large", 413)
    if not raw:
        raise CoverRejectedError("cover_bad_type", 415)
    return _encode(raw)


def cover_state(registry: Registry) -> CoverView:
    uploaded = registry.cover
    if uploaded is not None:
        kind = "upload"
        preset = None
        version = uploaded.version
        url = None
    elif registry.cover_preset:
        kind = "preset"
        preset = registry.cover_preset
        version = None
        url = None
    elif (registry.cover_image_url or "").strip():
        kind = "url"
        preset = None
        version = None
        url = registry.cover_image_url
    else:
        kind = "default"
        preset = None
        version = None
        url = None
    return CoverView(
        kind=kind,
        preset=preset,
        version=version,
        url=url,
        focus_x=registry.cover_focus_x,
        focus_y=registry.cover_focus_y,
        zoom=registry.cover_zoom,
    )


def published_registry_id(session: Session, slug: str) -> UUID | None:
    return session.execute(
        select(Registry.id).where(Registry.slug == slug, Registry.published_at.is_not(None))
    ).scalar_one_or_none()


def cover_file(session: Session, registry_id: UUID) -> tuple[bytes, str] | None:
    row = session.execute(
        select(RegistryCover)
        .where(RegistryCover.registry_id == registry_id)
        .options(undefer(RegistryCover.data))
    ).scalar_one_or_none()
    if row is None:
        return None
    return bytes(row.data), row.mime


def _encode(raw: bytes) -> EncodedCover:
    try:
        with Image.open(io.BytesIO(raw)) as image:
            if (image.format or "").upper() not in _ALLOWED_FORMATS:
                raise CoverRejectedError("cover_bad_type", 415)
            width, height = image.size
            if width * height > MAX_COVER_PIXELS:
                raise CoverRejectedError("cover_bad_type", 415)
            image.load()
            transposed = ImageOps.exif_transpose(image)
            framed = _flatten(transposed)
            framed.thumbnail((_MAX_EDGE, _MAX_EDGE), Image.Resampling.LANCZOS)
            clean = Image.new(framed.mode, framed.size)
            clean.paste(framed, (0, 0))
            out = io.BytesIO()
            clean.save(out, format="WEBP", quality=82)
            return EncodedCover(out.getvalue(), "image/webp", clean.width, clean.height)
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise CoverRejectedError("cover_bad_type", 415) from None


def _flatten(image: Image.Image) -> Image.Image:
    if image.mode in ("RGB", "RGBA"):
        return image
    if "A" in image.getbands():
        return image.convert("RGBA")
    return image.convert("RGB")
