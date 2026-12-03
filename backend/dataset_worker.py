import json
import sys
import traceback
from pathlib import Path


EVENT_PREFIX = "DATASET_EVENT:"


def emit_event(event_type, payload):
    event = {
        "type": event_type,
        "payload": payload
    }

    print(
        EVENT_PREFIX + json.dumps(
            event,
            ensure_ascii=False,
            allow_nan=False
        ),
        flush=True
    )


def run_worker(config):
    from src.dataset_pipeline import DatasetPipeline

    emit_event("started", {
        "job_id": config["job_id"]
    })

    pipeline = DatasetPipeline(
        model_id=config["model_id"],
        category=config["category"],
        output_dir=Path(config["output_dir"]),
        use_gpu=config.get("use_gpu", True),
        parallel=config.get("parallel", True)
    )

    def on_progress(progress):
        emit_event("progress", progress)

    report = pipeline.run(
        config["video_paths"],
        progress_callback=on_progress
    )

    emit_event("result", {
        "status": report["status"],
        "statistics": report["statistics"],
        "archive": report.get("archive"),
        "report_path": str(
            pipeline.output_dir / "report.json"
        )
    })

    return report


def main():
    try:
        if len(sys.argv) != 2:
            raise ValueError("Worker configuration path required")

        config_path = Path(sys.argv[1])

        with config_path.open("r", encoding="utf-8") as file:
            config = json.load(file)

        import os
        from backend.parent_watchdog import (
            start_parent_watchdog,
            parent_is_alive
        )

        parent_pid = int(os.environ["DATASET_PARENT_PID"])
        parent_created_at = float(
            os.environ["DATASET_PARENT_CREATED_AT"]
        )

        if not parent_is_alive(parent_pid, parent_created_at):
            raise RuntimeError("Backend parent is no longer alive")

        start_parent_watchdog(
            parent_pid=parent_pid,
            parent_created_at=parent_created_at
        )

        from backend.instance_lock import BackendInstanceLock

        worker_lock_path = (
            config_path.resolve().parents[2]
            / "worker.lock"
        )

        with BackendInstanceLock(worker_lock_path):
            if not parent_is_alive(
                parent_pid,
                parent_created_at
            ):
                raise RuntimeError(
                    "Backend parent exited before worker initialization"
                )

            run_worker(config)
        return 0

    except Exception as error:
        emit_event("error", {
            "message": str(error),
            "error_type": type(error).__name__
        })

        traceback.print_exc(file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
