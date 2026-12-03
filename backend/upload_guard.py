from threading import Lock
from contextlib import contextmanager


class UploadBusyError(Exception):
    pass


_upload_lock = Lock()


@contextmanager
def upload_guard():
    acquired = _upload_lock.acquire(blocking=False)

    if not acquired:
        raise UploadBusyError(
            "Another upload is currently in progress"
        )

    try:
        yield
    finally:
        _upload_lock.release()
