import json
import time
from pathlib import Path

from backend.instance_lock import (
    BackendInstanceLock,
    InstanceLockError
)
from backend.job_recovery import recover_interrupted_jobs
from backend.worker_cleanup import cleanup_worker_output


def recover_backend_startup(store, timeout=30):
    root = Path(store.root).resolve()

    worker_lock = BackendInstanceLock(
        root / "worker.lock"
    )

    deadline = time.monotonic() + timeout

    while True:
        try:
            worker_lock.acquire()
            break

        except InstanceLockError:
            if time.monotonic() >= deadline:
                raise RuntimeError(
                    "Previous worker is still active"
                )

            time.sleep(0.5)

    try:
        recovery = recover_interrupted_jobs(store)

        cleanup_results = []
        cleanup_errors = []

        records = store.list_records()

        cleanup_errors.extend(records["errors"])

        terminal_statuses = {
            "failed",
            "cancelled",
            "completed",
            "partial_success",
            "no_exported_clips"
        }

        for record in records["records"]:
            status = record["status"]

            if status not in terminal_statuses:
                continue

            job_id = record["job_id"]
            worker_dir = root / "workers" / job_id
            config_path = worker_dir / "config.json"

            try:
                if not worker_dir.exists():
                    continue

                if (
                    worker_dir.is_symlink()
                    or config_path.is_symlink()
                    or not worker_dir.resolve().is_relative_to(
                        root / "workers"
                    )
                ):
                    raise ValueError("Unsafe worker path")

                result = cleanup_worker_output(
                    config_path,
                    status
                )

                cleanup_results.append({
                    "job_id": job_id,
                    **result
                })

                (worker_dir / "cleanup.json").write_text(
                    json.dumps(result, indent=2),
                    encoding="utf-8"
                )

                cleanup_errors.extend(result["errors"])

            except (OSError, ValueError) as error:
                cleanup_errors.append({
                    "job_id": job_id,
                    "error": str(error)
                })

        return {
            **recovery,
            "cleanup_results": cleanup_results,
            "cleanup_errors": cleanup_errors,
            "success": (
                not recovery["errors"]
                and not cleanup_errors
            )
        }

    finally:
        worker_lock.release()
