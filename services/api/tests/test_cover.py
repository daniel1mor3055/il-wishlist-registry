"""Cover upload, placement, and who is allowed to see the bytes.

D64: the file is re-encoded to WebP with no EXIF. D30: an unpublished list's
cover is the same 404 as a slug that does not exist.
"""

from __future__ import annotations

import io
import struct
import zlib

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageFile
from PIL.ExifTags import IFD
from PIL.TiffImagePlugin import IFDRational
from sqlalchemy.orm import Session

from app.registry.models import Registry
from tests.factories import make_couple, make_registry, sign_in

ME = "/api/v1/me"


def _pair(session: Session, *, published: bool = True) -> tuple[dict[str, str], Registry]:
    couple = make_couple(session)
    registry = make_registry(session, couple=couple, published=published)
    return {"X-Session-Token": sign_in(session, couple)}, registry


def _png_with_gps() -> bytes:
    image = Image.new("RGB", (2500, 16), (18, 92, 160))
    exif = image.getexif()
    gps = exif.get_ifd(IFD.GPSInfo)
    gps[1] = "N"
    gps[2] = (IFDRational(31, 1), IFDRational(47, 1), IFDRational(12, 1))
    gps[3] = "E"
    gps[4] = (IFDRational(35, 1), IFDRational(13, 1), IFDRational(5, 1))
    raw = io.BytesIO()
    image.save(raw, format="PNG", exif=exif.tobytes())
    return raw.getvalue()


def _put(client: TestClient, headers: dict[str, str], payload: bytes, name: str, mime: str):
    return client.put(
        f"{ME}/registry/cover",
        headers=headers,
        files={"file": (name, payload, mime)},
    )


def test_upload_strips_exif_and_is_served_as_webp(
    client: TestClient, session: Session
) -> None:
    """D64. GPS must not survive the re-encode, and the long side stops at 2400."""
    headers, registry = _pair(session)
    source = _png_with_gps()
    source_gps = Image.open(io.BytesIO(source)).getexif().get_ifd(IFD.GPSInfo)
    assert dict(source_gps), "fixture PNG must carry GPS so the strip is actually tested"

    saved = _put(client, headers, source, "baby.png", "image/png")
    assert saved.status_code == 200
    body = saved.json()
    assert body["cover"]["kind"] == "upload"
    assert body["cover"]["version"] == 1
    assert body["cover"]["preset"] is None
    assert body["cover"]["url"] is None
    assert body["cover"]["focusX"] == 0.5
    assert body["cover"]["zoom"] == 1
    assert body["coverImageUrl"] == "https://example.test/cover.jpg"

    served = client.get(f"/api/v1/public/registries/{registry.slug}/cover")
    assert served.status_code == 200
    assert served.headers["content-type"].startswith("image/webp")
    assert served.headers["cache-control"] == "public, max-age=31536000, immutable"
    webp = Image.open(io.BytesIO(served.content))
    assert webp.format == "WEBP"
    assert webp.size[0] == 2400
    assert max(webp.size) <= 2400
    assert not webp.getexif()
    assert not webp.getexif().get_ifd(IFD.GPSInfo)

    owner = client.get(f"{ME}/registry/cover", headers=headers)
    assert owner.status_code == 200
    assert owner.content == served.content
    assert owner.headers["cache-control"] == "private, max-age=31536000, immutable"

    again = _put(client, headers, source, "baby.png", "image/png")
    assert again.status_code == 200
    assert again.json()["cover"]["version"] == 2

    removed = client.delete(f"{ME}/registry/cover", headers=headers)
    assert removed.status_code == 204
    after = client.get(f"{ME}/registry", headers=headers).json()
    assert after["cover"]["kind"] == "url"
    assert client.get(f"{ME}/registry/cover", headers=headers).status_code == 404


def test_cover_rejects_oversized_and_non_image_bytes(
    client: TestClient, session: Session
) -> None:
    headers, _registry = _pair(session)
    huge = b"\x00" * (10 * 1024 * 1024 + 1)
    too_big = _put(client, headers, huge, "big.png", "image/png")
    assert too_big.status_code == 413
    assert too_big.json()["detail"]["code"] == "cover_too_large"

    text = _put(client, headers, b"not-a-photo", "note.txt", "text/plain")
    assert text.status_code == 415
    assert text.json()["detail"]["code"] == "cover_bad_type"

    gif = io.BytesIO()
    Image.new("RGB", (8, 8), (0, 128, 0)).save(gif, format="GIF")
    sniffed = _put(client, headers, gif.getvalue(), "anim.gif", "image/gif")
    assert sniffed.status_code == 415
    assert sniffed.json()["detail"]["code"] == "cover_bad_type"


def _png_claiming(width: int, height: int) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        crc = struct.pack(">I", zlib.crc32(kind + data))
        return struct.pack(">I", len(data)) + kind + data + crc

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(b"\x00" * 64))
        + chunk(b"IEND", b"")
    )


def test_a_header_claiming_too_many_pixels_is_refused_before_decoding(
    client: TestClient, session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    headers, _registry = _pair(session)
    bomb = _png_claiming(9000, 9000)
    assert Image.open(io.BytesIO(bomb)).size == (9000, 9000)

    def never_decode(self: ImageFile.ImageFile) -> None:
        raise AssertionError("the pixel check must run before load()")

    monkeypatch.setattr(ImageFile.ImageFile, "load", never_decode)
    refused = _put(client, headers, bomb, "bomb.png", "image/png")
    assert refused.status_code == 415
    assert refused.json()["detail"]["code"] == "cover_bad_type"


def test_cover_bytes_are_owner_only_and_unpublished_stays_404(
    client: TestClient, session: Session
) -> None:
    """D30. A guest, and a couple who is not the owner, cannot fetch the bytes."""
    headers, registry = _pair(session, published=False)
    uploaded = _put(client, headers, _png_with_gps(), "baby.png", "image/png")
    assert uploaded.status_code == 200

    public = client.get(f"/api/v1/public/registries/{registry.slug}/cover")
    missing = client.get("/api/v1/public/registries/no-such-cover/cover")
    assert public.status_code == missing.status_code == 404
    assert public.json() == missing.json() == {"detail": {"code": "registry_not_found"}}

    owner = client.get(f"{ME}/registry/cover", headers=headers)
    assert owner.status_code == 200
    assert owner.headers["content-type"].startswith("image/webp")

    stranger = {"X-Session-Token": sign_in(session, make_couple(session))}
    denied = client.get(f"{ME}/registry/cover", headers=stranger)
    assert denied.status_code == 404
    assert denied.json()["detail"]["code"] == "no_registry"
    assert denied.content != owner.content

    assert client.put(
        f"{ME}/registry/cover",
        files={"file": ("baby.png", _png_with_gps(), "image/png")},
    ).status_code == 401
    assert client.get(f"{ME}/registry/cover").status_code == 401
    assert client.delete(f"{ME}/registry/cover").status_code == 401


def test_preset_clears_the_upload(client: TestClient, session: Session) -> None:
    headers, registry = _pair(session)
    assert _put(client, headers, _png_with_gps(), "baby.png", "image/png").status_code == 200

    refused = client.patch(f"{ME}/registry", headers=headers, json={"coverPreset": "dragon"})
    assert refused.status_code == 422
    assert client.get(f"{ME}/registry", headers=headers).json()["cover"]["kind"] == "upload"

    saved = client.patch(f"{ME}/registry", headers=headers, json={"coverPreset": "teddy"})
    assert saved.status_code == 200
    body = saved.json()
    assert body["cover"]["kind"] == "preset"
    assert body["cover"]["preset"] == "teddy"
    assert body["cover"]["version"] is None
    assert client.get(f"{ME}/registry/cover", headers=headers).status_code == 404

    public_bytes = client.get(f"/api/v1/public/registries/{registry.slug}/cover")
    assert public_bytes.status_code == 404
    assert public_bytes.json()["detail"]["code"] == "cover_not_found"
    public = client.get(f"/api/v1/public/registries/{registry.slug}").json()
    assert public["cover"]["kind"] == "preset"
    assert public["cover"]["preset"] == "teddy"


def test_focus_and_zoom_stay_inside_the_arch(client: TestClient, session: Session) -> None:
    headers, registry = _pair(session)
    saved = client.patch(
        f"{ME}/registry",
        headers=headers,
        json={"coverFocusX": 0, "coverFocusY": 1, "coverZoom": 3},
    )
    assert saved.status_code == 200
    cover = saved.json()["cover"]
    assert (cover["focusX"], cover["focusY"], cover["zoom"]) == (0, 1, 3)

    public = client.get(f"/api/v1/public/registries/{registry.slug}").json()["cover"]
    assert (public["focusX"], public["focusY"], public["zoom"]) == (0, 1, 3)

    for payload in (
        {"coverFocusX": -0.01},
        {"coverFocusX": 1.01},
        {"coverFocusY": -0.01},
        {"coverFocusY": 1.01},
        {"coverZoom": 0.99},
        {"coverZoom": 3.01},
    ):
        assert client.patch(f"{ME}/registry", headers=headers, json=payload).status_code == 422
