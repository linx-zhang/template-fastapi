from app.core.jobs import FAILED, QUEUED, RUNNING, SUCCEEDED, is_active


def test_active_job_statuses():
    assert is_active(QUEUED)
    assert is_active(RUNNING)
    assert not is_active(SUCCEEDED)
    assert not is_active(FAILED)
