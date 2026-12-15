import pytest

from app.domain.conversion import ConversionState, InvalidTransition, can_download, transition


def test_conversion_requires_successful_synthesis_before_download():
    assert not can_download(ConversionState.QUEUED)
    assert not can_download(ConversionState.PROCESSING)
    assert can_download(ConversionState.COMPLETED)
    assert not can_download(ConversionState.FAILED)
    assert not can_download(ConversionState.EXPIRED)


def test_conversion_state_machine_rejects_resurrection():
    assert (
        transition(ConversionState.QUEUED, ConversionState.PROCESSING) == ConversionState.PROCESSING
    )
    assert (
        transition(ConversionState.PROCESSING, ConversionState.COMPLETED)
        == ConversionState.COMPLETED
    )
    with pytest.raises(InvalidTransition):
        transition(ConversionState.COMPLETED, ConversionState.PROCESSING)
    with pytest.raises(InvalidTransition):
        transition(ConversionState.EXPIRED, ConversionState.COMPLETED)
