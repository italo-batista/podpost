"""Conversion lifecycle states and the allowed transitions between them."""

from enum import StrEnum


class ConversionState(StrEnum):
    """Lifecycle state; ``completed``, ``failed``, and ``expired`` are terminal for the worker."""

    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    EXPIRED = "expired"


class InvalidTransition(ValueError):
    """A state change not permitted by the lifecycle."""


_ALLOWED_TRANSITIONS = {
    ConversionState.QUEUED: {
        ConversionState.PROCESSING,
        ConversionState.FAILED,
        ConversionState.EXPIRED,
    },
    ConversionState.PROCESSING: {
        ConversionState.COMPLETED,
        ConversionState.FAILED,
        ConversionState.EXPIRED,
    },
    ConversionState.COMPLETED: {ConversionState.EXPIRED},
    ConversionState.FAILED: {ConversionState.EXPIRED},
    ConversionState.EXPIRED: set(),
}


def transition(current: ConversionState, target: ConversionState) -> ConversionState:
    """Return ``target`` if the lifecycle allows it, otherwise raise :class:`InvalidTransition`."""
    if target not in _ALLOWED_TRANSITIONS[current]:
        raise InvalidTransition(f"Cannot transition conversion from {current} to {target}")
    return target


def can_download(state: ConversionState) -> bool:
    """Audio is downloadable only for completed, unexpired conversions."""
    return state is ConversionState.COMPLETED
