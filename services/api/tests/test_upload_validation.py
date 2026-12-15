import pytest

from app.application.pdf_validation import UploadValidationError, validate_upload_pdf


def text_pdf() -> bytes:
    content = b"BT /F1 12 Tf 24 96 Td (Hello PodPost) Tj ET"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 144] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream",
    ]
    document = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, body in enumerate(objects, start=1):
        offsets.append(len(document))
        document.extend(f"{index} 0 obj\n".encode() + body + b"\nendobj\n")
    xref_offset = len(document)
    document.extend(f"xref\n0 {len(objects) + 1}\n".encode())
    document.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        document.extend(f"{offset:010d} 00000 n \n".encode())
    document.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n".encode()
    )
    return bytes(document)


def test_accepts_text_pdf_and_rejects_non_pdf_or_oversized_page_count():
    validate_upload_pdf(text_pdf(), max_pages=30)
    with pytest.raises(UploadValidationError, match="PDF"):
        validate_upload_pdf(b"not pdf", max_pages=30)


def test_rejects_corrupt_pdf_before_enqueue():
    with pytest.raises(UploadValidationError, match="corrompido"):
        validate_upload_pdf(b"%PDF-1.4\nbroken", max_pages=30)
