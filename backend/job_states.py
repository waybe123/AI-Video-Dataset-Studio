from enum import Enum


class JobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    CANCELLING = "cancelling"
    CANCELLED = "cancelled"
    COMPLETED = "completed"
    PARTIAL_SUCCESS = "partial_success"
    FAILED = "failed"
    NO_EXPORTED_CLIPS = "no_exported_clips"


TERMINAL_STATES = frozenset({
    JobStatus.CANCELLED,
    JobStatus.COMPLETED,
    JobStatus.PARTIAL_SUCCESS,
    JobStatus.FAILED,
    JobStatus.NO_EXPORTED_CLIPS
})


ACTIVE_STATES = frozenset({
    JobStatus.QUEUED,
    JobStatus.RUNNING,
    JobStatus.CANCELLING
})


def is_terminal(status):
    return JobStatus(status) in TERMINAL_STATES


def is_active(status):
    return JobStatus(status) in ACTIVE_STATES


ALLOWED_TRANSITIONS = {
    JobStatus.QUEUED: frozenset({
        JobStatus.RUNNING,
        JobStatus.CANCELLED,
        JobStatus.FAILED
    }),
    JobStatus.RUNNING: frozenset({
        JobStatus.CANCELLING,
        JobStatus.COMPLETED,
        JobStatus.PARTIAL_SUCCESS,
        JobStatus.FAILED,
        JobStatus.NO_EXPORTED_CLIPS
    }),
    JobStatus.CANCELLING: frozenset({
        JobStatus.CANCELLED,
        JobStatus.FAILED
    })
}


def can_transition(current_status, next_status):
    current = JobStatus(current_status)
    target = JobStatus(next_status)

    return target in ALLOWED_TRANSITIONS.get(
        current, frozenset()
    )


def validate_transition(current_status, next_status):
    if not can_transition(current_status, next_status):
        raise ValueError(
            f"Invalid job transition: "
            f"{current_status} -> {next_status}"
        )

    return JobStatus(next_status)
