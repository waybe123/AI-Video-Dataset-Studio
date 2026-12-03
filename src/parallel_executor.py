from concurrent.futures import ThreadPoolExecutor
from collections import deque
from dataclasses import dataclass


@dataclass
class TaskResult:
    index: int
    success: bool
    value: object = None
    error: str = None


class ParallelExecutor:

    def __init__(self, workers=1, max_pending=None):
        self.workers = int(workers)

        if self.workers < 1:
            raise ValueError("workers must be positive")

        self.max_pending = (
            int(max_pending)
            if max_pending is not None
            else self.workers * 2
        )

        if self.max_pending < self.workers:
            raise ValueError(
                "max_pending must be >= workers"
            )

    @staticmethod
    def _execute(function, index, task):
        try:
            return TaskResult(
                index=index,
                success=True,
                value=function(task)
            )

        except Exception as error:
            return TaskResult(
                index=index,
                success=False,
                error=f"{type(error).__name__}: {error}"
            )

    def run(self, function, tasks):
        iterator = iter(enumerate(tasks))
        pending = deque()

        with ThreadPoolExecutor(
            max_workers=self.workers
        ) as executor:

            def submit_next():
                try:
                    index, task = next(iterator)
                except StopIteration:
                    return False

                future = executor.submit(
                    self._execute,
                    function,
                    index,
                    task
                )

                pending.append(future)
                return True

            for _ in range(self.max_pending):
                if not submit_next():
                    break

            while pending:
                future = pending.popleft()
                result = future.result()

                submit_next()

                yield result
