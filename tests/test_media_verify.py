import hashlib
import struct
import unittest
import zlib
from pathlib import Path
from tempfile import TemporaryDirectory

from media_verify import LocalMediaVerifier, inspect_media

try:
    from PIL import Image
except ImportError:
    Image = None


def _png_1x1() -> bytes:
    def chunk(name: bytes, data: bytes) -> bytes:
        body = name + data
        return (
            struct.pack(">I", len(data))
            + body
            + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)
        )

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">2I5B", 1, 1, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(b"\x00\xff\x00\x00"))
        + chunk(b"IEND", b"")
    )


class MediaInspectionTests(unittest.TestCase):
    def test_missing_file_returns_unavailable_without_a_hash(self):
        result = inspect_media("missing-image.png")

        self.assertEqual(result["status"], "unavailable")
        self.assertIsNone(result["sha256"])
        self.assertEqual(result["authenticity_status"], "unverified")

    def test_png_without_exif_reports_measured_hash_format_and_exif_status(self):
        content = _png_1x1()
        with TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "fixture.png"
            path.write_bytes(content)

            result = inspect_media(path)

        self.assertEqual(result["status"], "available")
        self.assertEqual(result["sha256"], hashlib.sha256(content).hexdigest())
        self.assertEqual(result["size_bytes"], len(content))
        self.assertEqual(result["format"], "PNG")
        self.assertTrue(result["signals"]["signature_detected"])
        self.assertEqual(result["authenticity_status"], "unverified")
        if Image is None:
            self.assertEqual(result["metadata_status"], "not_checked")
            self.assertIsNone(result["signals"]["exif_present"])
        else:
            self.assertEqual(result["metadata_status"], "not_present")
            self.assertFalse(result["signals"]["exif_present"])

    @unittest.skipIf(Image is None, "Install the optional media extra to test EXIF parsing.")
    def test_jpeg_exif_is_reported_as_metadata_not_authenticity_proof(self):
        import io

        exif = Image.Exif()
        exif[306] = "2026:12:01 12:00:00"
        image_buffer = io.BytesIO()
        Image.new("RGB", (2, 2), color="red").save(
            image_buffer, format="JPEG", exif=exif
        )
        with TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "fixture.jpg"
            path.write_bytes(image_buffer.getvalue())

            result = LocalMediaVerifier().verify(path)

        self.assertEqual(result["format"], "JPEG")
        self.assertEqual(result["metadata_status"], "available")
        self.assertIn("DateTime", result["metadata"]["exif_tags"])
        self.assertEqual(result["authenticity_status"], "unverified")
        self.assertTrue(
            any("do not prove" in item for item in result["limitations"])
        )

    def test_video_container_signature_does_not_claim_exif_inspection(self):
        with TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "sample.mp4"
            path.write_bytes(b"\x00\x00\x00\x18ftypisom" + b"\x00" * 8)

            result = inspect_media(path)

        self.assertEqual(result["format"], "MP4")
        self.assertEqual(result["metadata_status"], "not_applicable")
        self.assertFalse(result["signals"]["extension_mismatch"])

    def test_unknown_signature_is_not_promoted_to_a_detected_format(self):
        with TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "unknown.bin"
            path.write_bytes(b"not a recognized media signature")

            result = inspect_media(path)

        self.assertIsNone(result["format"])
        self.assertEqual(result["format_detection"], "unknown")
        self.assertFalse(result["signals"]["signature_detected"])


if __name__ == "__main__":
    unittest.main()
