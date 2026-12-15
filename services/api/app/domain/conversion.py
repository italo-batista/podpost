from enum import StrEnum


class ConversionState(StrEnum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    EXPIRED = "expired"


class InvalidTransition(ValueError):
    pass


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
    if target not in _ALLOWED_TRANSITIONS[current]:
        raise InvalidTransition(f"Cannot transition conversion from {current} to {target}")
    return target


def can_download(state: ConversionState) -> bool:
    return state is ConversionState.COMPLETED
