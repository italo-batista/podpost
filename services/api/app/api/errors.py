"""Safe problem responses for the public API."""

from __future__ import annotations

from fastapi import HTTPException, status

SAFE_MESSAGES = {
    "unsupported_pdf": "Este PDF não é compatível. Envie um PDF válido e sem senha.",
    "no_extractable_text": "Não encontramos texto selecionável neste PDF.",
    "provider_unavailable": (
        "O serviço de áudio está temporariamente indisponível. Tente novamente."
    ),
    "provider_rejected_request": "O serviço de áudio não aceitou este documento. Tente outro PDF.",
    "synthesis_failed": "Não foi possível concluir o áudio. Tente novamente com este ou outro PDF.",
    "processing_timeout": "A conversão demorou mais que o esperado. Tente novamente.",
    "request_limit": "O limite temporário de solicitações foi atingido. Tente novamente em breve.",
    "concurrency_limit": "Esta instância está ocupada. Tente novamente em breve.",
}


class ApiProblem(HTTPException):
    """HTTP error with a stable ``code`` and a user-safe localized ``message``."""

    def __init__(self, status_code: int, code: str, message: str | None = None):
        super().__init__(
            status_code=status_code,
            detail={
                "code": code,
                "message": message
                or SAFE_MESSAGES.get(code, "Não foi possível processar a solicitação."),
            },
            headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"},
        )


def rate_limit_problem(code: str) -> ApiProblem:
    """Build the 429 problem for a request-rate or concurrency limit code."""
    return ApiProblem(status.HTTP_429_TOO_MANY_REQUESTS, code)
