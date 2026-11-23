"""Text extraction and validation for uploaded scheme notices."""

from __future__ import annotations

from io import BytesIO

import pymupdf as fitz
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_NOTICE_CHARACTERS = 100_000
MIN_NOTICE_CHARACTERS = 40
MAX_IMAGE_PIXELS = 40_000_000
MAX_IMAGE_DIMENSION = 3072


class DocumentError(ValueError):
    """A user-actionable document parsing or validation error."""


def extract_notice(filename: str, content: bytes) -> str:
    suffix = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if suffix in {"png", "jpg", "jpeg", "webp"}:
        raise DocumentError(
            "Image notices are analyzed directly by Gemini. Use prepare_notice_image "
            "to validate and prepare this image."
        )
    if suffix not in {"pdf", "txt"}:
        raise DocumentError("Unsupported file type. Upload a PDF, TXT, PNG, JPG, or WEBP file.")
    if not content:
        raise DocumentError("The uploaded file is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise DocumentError("This file is larger than 10 MB. Please upload a smaller file.")

    if suffix == "txt":
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise DocumentError(
                "Could not read this TXT file as UTF-8. Please save it as UTF-8 and retry."
            ) from None
    else:
        text = _extract_pdf(content)

    text = _clean_text(text)
    validate_notice(text)
    return text


def prepare_notice_image(content: bytes) -> tuple[bytes, str]:
    """Validate an uploaded notice image, apply EXIF orientation, and normalize to JPEG."""
    if not content:
        raise DocumentError("The uploaded image is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise DocumentError("This image is larger than 10 MB. Please upload a smaller image.")

    try:
        with Image.open(BytesIO(content)) as image:
            if image.format not in {"PNG", "JPEG", "WEBP"}:
                raise DocumentError("Unsupported image type. Upload a PNG, JPG, or WEBP image.")
            if image.width * image.height > MAX_IMAGE_PIXELS:
                raise DocumentError(
                    "This image has too many pixels to process. Please use a smaller image."
                )
            image.load()
            oriented = ImageOps.exif_transpose(image)
            if oriented.width > MAX_IMAGE_DIMENSION or oriented.height > MAX_IMAGE_DIMENSION:
                oriented.thumbnail((MAX_IMAGE_DIMENSION, MAX_IMAGE_DIMENSION))
            if oriented.mode in {"RGBA", "LA"} or "transparency" in oriented.info:
                rgba = oriented.convert("RGBA")
                background = Image.new("RGB", rgba.size, "white")
                background.paste(rgba, mask=rgba.getchannel("A"))
                normalized = background
            else:
                normalized = oriented.convert("RGB")

            output = BytesIO()
            normalized.save(output, format="JPEG", quality=92, optimize=True)
            return output.getvalue(), "image/jpeg"
    except DocumentError:
        raise
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        OSError,
        UnidentifiedImageError,
        ValueError,
    ):
        raise DocumentError(
            "Could not read this image. Upload a valid PNG, JPG, or WEBP file and retry."
        ) from None


def _extract_pdf(content: bytes) -> str:
    try:
        with fitz.open(stream=BytesIO(content), filetype="pdf") as document:
            return "\n\n".join(page.get_text("text") for page in document)
    except (fitz.FileDataError, fitz.EmptyFileError, RuntimeError, ValueError):
        raise DocumentError(
            "Could not read this PDF. Check that it is a valid, unencrypted PDF and retry."
        ) from None


def validate_notice(text: str) -> str:
    cleaned = _clean_text(text)
    if len(cleaned) < MIN_NOTICE_CHARACTERS:
        raise DocumentError(
            f"Please provide at least {MIN_NOTICE_CHARACTERS} characters of notice text."
        )
    if len(cleaned) > MAX_NOTICE_CHARACTERS:
        raise DocumentError(
            "The extracted notice is too large (over 100,000 characters). "
            "Please upload a shorter document."
        )
    return cleaned


def _clean_text(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.replace("\x00", "").splitlines()).strip()
