"""PDF compatibility checks and text chunking for synthesis."""

from __future__ import annotations

import io
from dataclasses import dataclass

from pypdf import PdfReader
from pypdf.errors import PdfReadError


class PdfCompatibilityError(ValueError):
    """An incompatible PDF, carrying the safe failure code reported to the API."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class PdfInfo:
    """Page count and extractable character count of a validated PDF."""

    pages: int
    text_characters: int


def validate_pdf(content: bytes, max_pages: int = 30) -> PdfInfo:
    """Repeat the API's upload checks; the worker does not trust queued input."""
    if not content.startswith(b"%PDF-"):
        raise PdfCompatibilityError("unsupported_pdf", "The uploaded file is not a PDF.")
    try:
        reader = PdfReader(io.BytesIO(content), strict=True)
        if reader.is_encrypted:
            raise PdfCompatibilityError(
                "unsupported_pdf", "Password-protected PDFs are not supported."
            )
        pages = len(reader.pages)
        if pages < 1:
            raise PdfCompatibilityError("unsupported_pdf", "The PDF does not contain any pages.")
        if pages > max_pages:
            raise PdfCompatibilityError(
                "unsupported_pdf", f"PDFs are limited to {max_pages} pages."
            )
        text_characters = sum(len(page.extract_text() or "") for page in reader.pages)
    except PdfCompatibilityError:
        raise
    except (PdfReadError, ValueError, TypeError, KeyError) as error:
        raise PdfCompatibilityError(
            "unsupported_pdf", "The PDF is corrupt or cannot be read."
        ) from error
    if text_characters == 0:
        raise PdfCompatibilityError(
            "no_extractable_text", "No selectable text was found in the PDF."
        )
    return PdfInfo(pages=pages, text_characters=text_characters)


def extract_text_chunks(content: bytes, max_pages: int = 30, chunk_size: int = 4000) -> list[str]:
    """Split page text into chunks of at most ``chunk_size`` characters.

    Pages are kept together when they fit, so each provider request stays within typical
    input limits while preserving reading order.
    """
    validate_pdf(content, max_pages=max_pages)
    reader = PdfReader(io.BytesIO(content), strict=True)
    chunks: list[str] = []
    current = ""
    for page in reader.pages:
        page_text = (page.extract_text() or "").strip()
        if not page_text:
            continue
        if current and len(current) + len(page_text) + 2 > chunk_size:
            chunks.append(current)
            current = ""
        while len(page_text) > chunk_size:
            if current:
                chunks.append(current)
                current = ""
            chunks.append(page_text[:chunk_size])
            page_text = page_text[chunk_size:]
        current = f"{current}\n\n{page_text}".strip()
    if current:
        chunks.append(current)
    return chunks
