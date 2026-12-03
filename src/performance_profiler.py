import time
import threading
from contextlib import contextmanager


class PerformanceProfiler:

    def __init__(self):
        self.records = {}
        self.lock = threading.Lock()

    @contextmanager
    def measure(self, stage):
        started = time.perf_counter()
        failed = False

        try:
            yield

        except BaseException:
            failed = True
            raise

        finally:
            elapsed = time.perf_counter() - started

            with self.lock:
                record = self.records.setdefault(stage, {
                    "calls": 0,
                    "failures": 0,
                    "total_seconds": 0.0,
                    "max_seconds": 0.0
                })

                record["calls"] += 1
                record["failures"] += int(failed)
                record["total_seconds"] += elapsed

                record["max_seconds"] = max(
                    record["max_seconds"], elapsed
                )

    def summary(self):
        with self.lock:
            result = {}

            for stage, record in self.records.items():
                result[stage] = {
                    "calls": record["calls"],
                    "failures": record["failures"],
                    "total_seconds": round(
                        record["total_seconds"], 4
                    ),
                    "average_seconds": round(
                        record["total_seconds"] / record["calls"], 4
                    ),
                    "max_seconds": round(
                        record["max_seconds"], 4
                    )
                }

            return result
