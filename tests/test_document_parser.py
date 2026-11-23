import unittest
from io import BytesIO

import pymupdf as fitz
from PIL import Image

from src.utils.document_parser import (
    DocumentError,
    extract_notice,
    prepare_notice_image,
    validate_notice,
)


NOTICE = (
    "The education grant supports eligible students. Applicants must provide "
    "proof of enrollment and apply through their college office."
)


class DocumentParserTests(unittest.TestCase):
    def test_extracts_utf8_txt_and_removes_bom(self):
        content = ("\ufeff" + NOTICE).encode("utf-8")
        self.assertEqual(extract_notice("notice.txt", content), NOTICE)

    def test_extracts_pdf_text(self):
        document = fitz.open()
        page = document.new_page()
        page.insert_text((72, 72), NOTICE)
        content = document.tobytes()
        document.close()
        extracted = extract_notice("notice.pdf", content)
        self.assertIn("proof of enrollment", extracted)

    def test_rejects_unsupported_and_short_notices(self):
        with self.assertRaisesRegex(DocumentError, "Unsupported file type"):
            extract_notice("notice.docx", b"some content")
        with self.assertRaisesRegex(DocumentError, "at least 40 characters"):
            validate_notice("Too short.")

    def test_handles_scan_only_pdf_without_ocr(self):
        document = fitz.open()
        document.new_page()
        content = document.tobytes()
        document.close()
        with self.assertRaisesRegex(DocumentError, "at least 40 characters"):
            extract_notice("scan.pdf", content)

    def test_handles_corrupt_pdf(self):
        with self.assertRaisesRegex(DocumentError, "Could not read this PDF"):
            extract_notice("corrupt.pdf", b"not a PDF")

    def test_normalizes_jpg_png_and_webp_images(self):
        for format_name in ("JPEG", "PNG", "WEBP"):
            with self.subTest(format=format_name):
                source = BytesIO()
                Image.new("RGB", (480, 320), "white").save(source, format=format_name)
                normalized, mime_type = prepare_notice_image(source.getvalue())
                with Image.open(BytesIO(normalized)) as prepared:
                    self.assertEqual(prepared.format, "JPEG")
                    self.assertEqual(prepared.size, (480, 320))
                self.assertEqual(mime_type, "image/jpeg")

    def test_applies_exif_orientation(self):
        source = BytesIO()
        image = Image.new("RGB", (480, 320), "white")
        exif = image.getexif()
        exif[274] = 6
        image.save(source, format="JPEG", exif=exif)

        normalized, _ = prepare_notice_image(source.getvalue())
        with Image.open(BytesIO(normalized)) as prepared:
            self.assertEqual(prepared.size, (320, 480))

    def test_rejects_invalid_image_bytes(self):
        with self.assertRaisesRegex(DocumentError, "Could not read this image"):
            prepare_notice_image(b"not an image")


if __name__ == "__main__":
    unittest.main()
