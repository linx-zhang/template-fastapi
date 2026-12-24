IDLE = "idle"
QUEUED = "queued"
RUNNING = "running"
SUCCEEDED = "succeeded"
FAILED = "failed"
ACTIVE = frozenset({QUEUED, RUNNING})


def is_active(status: str) -> bool:
    return status in ACTIVE
