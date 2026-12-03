import json
import os
import re
import uuid
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def create_worker_config(job, root=None):
    job_id = job["job_id"]

    if not isinstance(job_id, str) or not re.fullmatch(
        r"[a-f0-9]{32}", job_id
    ):
        raise ValueError("Invalid job ID")

    root = Path(root or PROJECT_ROOT / "jobs").resolve()
    worker_dir = root / "workers" / job_id
    worker_dir.mkdir(parents=True, exist_ok=False)

    config_path = worker_dir / "config.json"

    config = {
        "job_id": job_id,
        "model_id": job["model_id"],
        "category": job["category"],
        "video_paths": job["video_paths"],
        "output_dir": str(
            worker_dir / "output"
        ),
        "use_gpu": True,
        "parallel": True
    }

    temporary = worker_dir / f".{uuid.uuid4().hex}.tmp"

    try:
        with temporary.open("x", encoding="utf-8") as file:
            json.dump(
                config,
                file,
                indent=2,
                ensure_ascii=False,
                allow_nan=False
            )
            file.flush()
            os.fsync(file.fileno())

        os.replace(temporary, config_path)

    except BaseException:
        temporary.unlink(missing_ok=True)
        worker_dir.rmdir()
        raise

    return config_path
