import logging

from app.adapters.logging import RedactingFilter


def test_log_filter_redacts_secrets_and_conversion_capabilities():
    record = logging.LogRecord(
        "podpost",
        logging.INFO,
        __file__,
        1,
        "Authorization: Bearer top-secret conversion /conversions/0123456789abcdef0123456789abcdef",
        (),
        None,
    )
    RedactingFilter().filter(record)
    rendered = record.getMessage()
    assert "top-secret" not in rendered
    assert "0123456789abcdef" not in rendered
