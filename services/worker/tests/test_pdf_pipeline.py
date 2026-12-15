import io

import pytest
from pypdf import PdfWriter

from app.pipeline.pdf_validation import PdfCompatibilityError, validate_pdf


def make_pdf(*, encrypted: bool = False) -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    if encrypted:
        writer.encrypt("test-password")
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def test_rejects_non_pdf_and_corrupt_documents():
    with pytest.raises(PdfCompatibilityError):
        validate_pdf(b"not a pdf")
    with pytest.raises(PdfCompatibilityError):
        validate_pdf(b"%PDF-1.7 corrupt")


def test_rejects_encrypted_and_no_text_documents():
    with pytest.raises(PdfCompatibilityError, match="protected"):
        validate_pdf(make_pdf(encrypted=True))
    with pytest.raises(PdfCompatibilityError, match="text"):
        validate_pdf(make_pdf())
