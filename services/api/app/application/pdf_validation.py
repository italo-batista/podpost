"""Upload-time PDF checks performed before a conversion is accepted."""

from __future__ import annotations

import io

from pypdf import PdfReader
from pypdf.errors import PdfReadError


class UploadValidationError(ValueError):
    """A rejected upload with its public problem code and HTTP status."""

    def __init__(self, code: str, message: str, status_code: int):
        super().__init__(message)
        self.code = code
        self.status_code = status_code


def validate_upload_pdf(content: bytes, max_pages: int) -> None:
    """Require an unencrypted PDF within the page limit that has selectable text.

    Raises :class:`UploadValidationError`; parser errors are reported as ``unsupported_pdf``.
    """
    if not content.startswith(b"%PDF-"):
        raise UploadValidationError(
            "unsupported_pdf", "Envie um arquivo PDF válido e sem senha.", 415
        )
    try:
        reader = PdfReader(io.BytesIO(content), strict=True)
        if reader.is_encrypted:
            raise UploadValidationError(
                "unsupported_pdf", "PDFs protegidos por senha não são aceitos.", 415
            )
        if not reader.pages or len(reader.pages) > max_pages:
            raise UploadValidationError(
                "unsupported_pdf", f"Envie um PDF com até {max_pages} páginas.", 415
            )
        if not any((page.extract_text() or "").strip() for page in reader.pages):
            raise UploadValidationError(
                "no_extractable_text",
                "Não encontramos texto selecionável neste PDF.",
                415,
            )
    except UploadValidationError:
        raise
    except (PdfReadError, ValueError, TypeError, KeyError) as error:
        raise UploadValidationError(
            "unsupported_pdf", "O PDF está corrompido ou não pode ser lido.", 415
        ) from error
