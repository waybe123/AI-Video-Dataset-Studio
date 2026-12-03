import json
import os
import re
from pathlib import Path
from threading import RLock
from uuid import uuid4


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class JobStore:

    def __init__(self, root=None):
        self.root = Path(root or PROJECT_ROOT / "jobs")
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock = RLock()

    def _record_path(self, job_id):
        if not isinstance(job_id, str) or not re.fullmatch(
            r"[a-f0-9]{32}", job_id
        ):
            raise ValueError("Invalid job ID")

        return self.root / f"{job_id}.json"

    def save(self, job):
        with self._lock:
            data = job.to_dict()
            destination = self._record_path(data["job_id"])

            temporary = self.root / (
                f".{data['job_id']}.{uuid4().hex}.tmp"
            )

            try:
                with temporary.open("x", encoding="utf-8") as file:
                    json.dump(
                        data,
                        file,
                        ensure_ascii=False,
                        indent=2,
                        allow_nan=False
                    )
                    file.flush()
                    os.fsync(file.fileno())

                os.replace(temporary, destination)

            finally:
                temporary.unlink(missing_ok=True)

            return destination

    def load(self, job_id):
        with self._lock:
            path = self._record_path(job_id)

            with path.open("r", encoding="utf-8") as file:
                return json.load(file)

    def exists(self, job_id):
        with self._lock:
            return self._record_path(job_id).is_file()

    def list_records(self):
        with self._lock:
            records = []
            errors = []

            for path in self.root.glob("*.json"):
                try:
                    job_id = path.stem
                    data = self.load(job_id)

                    if not isinstance(data, dict):
                        raise ValueError("Invalid job record")

                    if data.get("job_id") != job_id:
                        raise ValueError("Job ID mismatch")

                    records.append(data)

                except (OSError, ValueError) as error:
                    errors.append({
                        "filename": path.name,
                        "error": str(error)
                    })

            records.sort(
                key=lambda item: str(item.get("created_at", "")),
                reverse=True
            )

            return {
                "total_records": len(records),
                "records": records,
                "errors": errors
            }
