"""Read-only local media measurements and optional image EXIF inspection."""

from __future__ import annotations

import hashlib
import mimetypes
import os
from pathlib import Path
from typing import Any


CHUNK_SIZE = 1024 * 1024
IMAGE_MIME_TYPES = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "GIF": "image/gif",
    "WebP": "image/webp",
    "BMP": "image/bmp",
    "TIFF": "image/tiff",
}
SIGNATURES = (
    (lambda data: data.startswith(b"\xff\xd8\xff"), "JPEG"),
    (lambda data: data.startswith(b"\x89PNG\r\n\x1a\n"), "PNG"),
    (lambda data: data.startswith((b"GIF87a", b"GIF89a")), "GIF"),
    (lambda data: data.startswith(b"BM"), "BMP"),
    (
        lambda data: data.startswith((b"II*\x00", b"MM\x00*")),
        "TIFF",
    ),
    (
        lambda data: len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP",
        "WebP",
    ),
    (
        lambda data: len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"AVI ",
        "AVI",
    ),
    (
        lambda data: len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WAVE",
        "WAV",
    ),
    (
        lambda data: len(data) >= 12 and data[4:8] == b"ftyp" and data[8:12] == b"qt  ",
        "QuickTime",
    ),
    (lambda data: len(data) >= 8 and data[4:8] == b"ftyp", "MP4"),
    (lambda data: data.startswith(b"\x1a\x45\xdf\xa3"), "Matroska"),
    (lambda data: data.startswith(b"fLaC"), "FLAC"),
    (lambda data: data.startswith(b"OggS"), "Ogg"),
    (
        lambda data: data.startswith(b"ID3")
        or (len(data) >= 2 and data[0] == 0xFF and data[1] & 0xE0 == 0xE0),
        "MP3",
    ),
)
FORMAT_MIME_TYPES = {
    **IMAGE_MIME_TYPES,
    "AVI": "video/x-msvideo",
    "WAV": "audio/wav",
    "QuickTime": "video/quicktime",
    "MP4": "video/mp4",
    "Matroska": "video/x-matroska",
    "FLAC": "audio/flac",
    "Ogg": "application/ogg",
    "MP3": "audio/mpeg",
}


def _detect_format(header: bytes) -> str | None:
    for matches, media_format in SIGNATURES:
        if matches(header):
            return media_format
    return None


def _display_value(value: Any) -> Any:
    if isinstance(value, bytes):
        return {"bytes_hex_prefix": value[:32].hex(), "truncated": len(value) > 32}
    if isinstance(value, (str, int, float, bool)) or value is None:
        return str(value)[:256] if isinstance(value, str) else value
    if isinstance(value, (tuple, list)):
        return [_display_value(item) for item in value[:10]]
    return str(value)[:256]


def _inspect_image_metadata(path: Path) -> dict[str, Any]:
    try:
        from PIL import ExifTags, Image
    except ImportError:
        return {
            "status": "not_checked",
            "library": None,
            "metadata": {},
            "limitations": [
                "Pillow is not installed; absence of EXIF metadata cannot be concluded."
            ],
        }

    try:
        with Image.open(path) as image:
            exif = image.getexif()
            tags: dict[str, Any] = {}
            gps_present = False
            for tag_id, value in exif.items():
                tag_name = ExifTags.TAGS.get(tag_id, str(tag_id))
                if tag_name == "GPSInfo":
                    gps_present = True
                    continue
                if len(tags) >= 100:
                    break
                tags[tag_name] = _display_value(value)
            metadata = {
                "image_format": image.format,
                "width": image.width,
                "height": image.height,
                "mode": image.mode,
                "exif_tags": tags,
                "gps_metadata_present": gps_present,
            }
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        return {
            "status": "unavailable",
            "library": "Pillow",
            "metadata": {},
            "limitations": [
                f"Image metadata could not be read ({type(error).__name__})."
            ],
        }

    return {
        "status": "available" if tags or gps_present else "not_present",
        "library": "Pillow",
        "metadata": metadata,
        "limitations": [],
    }


def inspect_media(media: str | Path) -> dict[str, Any]:
    """Hash a local file, detect common media signatures, and inspect image EXIF.

    A successful read establishes only the measured properties of those bytes.
    It cannot establish capture provenance, editing history, or authenticity.
    """
    path = Path(media)
    if not path.is_file():
        return {
            "source": str(path),
            "status": "unavailable",
            "sha256": None,
            "size_bytes": None,
            "format": None,
            "format_detection": "unavailable",
            "mime_type": None,
            "metadata_status": "not_checked",
            "metadata": {},
            "authenticity_status": "unverified",
            "signals": {
                "hash_computed": False,
                "signature_detected": False,
                "extension_mismatch": None,
            },
            "limitations": ["The supplied path is not a readable regular file."],
        }

    digest = hashlib.sha256()
    bytes_read = 0
    try:
        with path.open("rb") as media_file:
            initial_stat = os.fstat(media_file.fileno())
            header = media_file.read(64)
            bytes_read += len(header)
            digest.update(header)
            while True:
                chunk = media_file.read(CHUNK_SIZE)
                if not chunk:
                    break
                bytes_read += len(chunk)
                digest.update(chunk)
            final_stat = os.fstat(media_file.fileno())
    except OSError as error:
        return {
            "source": str(path),
            "status": "unavailable",
            "sha256": None,
            "size_bytes": None,
            "format": None,
            "format_detection": "unavailable",
            "mime_type": None,
            "metadata_status": "not_checked",
            "metadata": {},
            "authenticity_status": "unverified",
            "signals": {
                "hash_computed": False,
                "signature_detected": False,
                "extension_mismatch": None,
            },
            "limitations": [f"The file could not be read ({type(error).__name__})."],
        }

    media_format = _detect_format(header)
    extension_mime_type, _ = mimetypes.guess_type(path.name)
    if extension_mime_type in {"application/octet-stream", "binary/octet-stream"}:
        extension_mime_type = None
    detected_mime_type = FORMAT_MIME_TYPES.get(media_format) if media_format else None
    mime_type = detected_mime_type or extension_mime_type
    extension_mismatch = (
        extension_mime_type != detected_mime_type
        if extension_mime_type and detected_mime_type
        else None
    )
    changed_during_read = (
        initial_stat.st_size != final_stat.st_size
        or bytes_read != final_stat.st_size
        or initial_stat.st_mtime_ns != final_stat.st_mtime_ns
    )

    limitations = [
        "SHA-256, size, signature, and metadata describe the file as read; they do not prove who created it or whether it was edited.",
        "No reverse-image search, trusted-source comparison, or forensic tamper analysis was performed.",
    ]
    if not media_format:
        limitations.append(
            "No supported media signature was detected; any reported MIME type is inferred from the file extension only."
        )
    if changed_during_read:
        limitations.append(
            "The file changed or its size differed while being read; hash and size may describe a partial snapshot."
        )

    metadata_result: dict[str, Any]
    if media_format in IMAGE_MIME_TYPES:
        metadata_result = _inspect_image_metadata(path)
        limitations.extend(metadata_result["limitations"])
    else:
        metadata_result = {
            "status": "not_applicable",
            "library": None,
            "metadata": {},
            "limitations": [],
        }
        limitations.append(
            "EXIF inspection applies to supported images only; video/audio container metadata is not parsed."
        )

    return {
        "source": str(path),
        "status": "partial" if changed_during_read else "available",
        "sha256": digest.hexdigest(),
        "size_bytes": bytes_read,
        "format": media_format,
        "format_detection": "signature" if media_format else "extension_only" if mime_type else "unknown",
        "mime_type": mime_type,
        "metadata_status": metadata_result["status"],
        "metadata": metadata_result["metadata"],
        "metadata_library": metadata_result["library"],
        "authenticity_status": "unverified",
        "signals": {
            "hash_computed": True,
            "signature_detected": media_format is not None,
            "extension_mismatch": extension_mismatch,
            "changed_during_read": changed_during_read,
            "exif_present": (
                metadata_result["status"] == "available"
                if media_format in IMAGE_MIME_TYPES
                else None
            ),
        },
        "limitations": limitations,
    }


class LocalMediaVerifier:
    """Protocol-compatible wrapper around :func:`inspect_media`."""

    def verify(self, media: str | Path) -> dict[str, Any]:
        """Return local file measurements without asserting authenticity."""
        return inspect_media(media)
