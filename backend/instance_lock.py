import os
from pathlib import Path


class InstanceLockError(RuntimeError):
    pass


class BackendInstanceLock:

    def __init__(self, path):
        self.path = Path(path).resolve()
        self._file = None

    def acquire(self):
        if self._file is not None:
            raise InstanceLockError("Lock already acquired")

        self.path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        file = self.path.open("a+b")

        try:
            if os.name == "nt":
                import msvcrt

                file.seek(0, os.SEEK_END)

                if file.tell() == 0:
                    file.write(b"\0")
                    file.flush()

                file.seek(0)

                msvcrt.locking(
                    file.fileno(),
                    msvcrt.LK_NBLCK,
                    1
                )

            else:
                import fcntl

                fcntl.flock(
                    file.fileno(),
                    fcntl.LOCK_EX | fcntl.LOCK_NB
                )

        except OSError as error:
            file.close()

            raise InstanceLockError(
                "Unable to acquire backend instance lock"
            ) from error

        self._file = file

        return self

    def release(self):
        if self._file is None:
            return

        file = self._file

        try:
            if os.name == "nt":
                import msvcrt

                file.seek(0)

                msvcrt.locking(
                    file.fileno(),
                    msvcrt.LK_UNLCK,
                    1
                )

            else:
                import fcntl

                fcntl.flock(
                    file.fileno(),
                    fcntl.LOCK_UN
                )

        finally:
            file.close()
            self._file = None

    def __enter__(self):
        return self.acquire()

    def __exit__(self, exc_type, exc_value, traceback):
        self.release()
