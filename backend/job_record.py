from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from uuid import uuid4

from backend.job_states import (
    JobStatus,
    validate_transition
)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


@dataclass
class JobRecord:
    model_id: str
    category: str
    video_paths: list[str]

    job_id: str = field(default_factory=lambda: uuid4().hex)
    status: JobStatus = JobStatus.QUEUED

    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)

    started_at: str | None = None
    finished_at: str | None = None

    progress: float = 0.0
    current_stage: str = "queued"

    processed_videos: int = 0
    exported_clips: int = 0

    archive_path: str | None = None
    error: str | None = None

    def transition(self, next_status):
        target = validate_transition(self.status, next_status)
        now = utc_now()

        self.status = target
        self.updated_at = now

        if target == JobStatus.RUNNING:
            self.started_at = now

        from backend.job_states import is_terminal

        if is_terminal(target):
            self.finished_at = now

    def to_dict(self):
        result = asdict(self)
        result["status"] = self.status.value
        result["total_videos"] = len(self.video_paths)
        return result

    @classmethod
    def from_dict(cls, data):
        from dataclasses import fields

        if not isinstance(data, dict):
            raise ValueError("Invalid job record")

        required = {
            "job_id",
            "model_id",
            "category",
            "video_paths",
            "status",
            "created_at",
            "updated_at"
        }

        if not required.issubset(data):
            raise ValueError("Missing required job fields")

        if not isinstance(data["video_paths"], list):
            raise ValueError("Invalid video paths")

        if not all(
            isinstance(path, str) for path in data["video_paths"]
        ):
            raise ValueError("Invalid video path")

        allowed_fields = {
            item.name for item in fields(cls)
        }

        values = {
            key: value
            for key, value in data.items()
            if key in allowed_fields
        }

        values["status"] = JobStatus(values["status"])

        return cls(**values)
