from threading import RLock

from backend.job_record import JobRecord
from backend.job_store import JobStore
from backend.job_states import is_active


class JobBusyError(Exception):
    pass


class JobManager:

    def __init__(self, store=None):
        self.store = store if store is not None else JobStore()
        self._lock = RLock()
        self._active_job = None

    def create_job(self, model_id, category, video_paths):
        with self._lock:
            if (
                self._active_job is not None
                and is_active(self._active_job.status)
            ):
                raise JobBusyError(
                    "Another dataset job is currently active"
                )

            if not video_paths:
                raise ValueError("No videos selected")

            job = JobRecord(
                model_id=model_id,
                category=category,
                video_paths=list(video_paths)
            )

            self.store.save(job)
            self._active_job = job

            return job.to_dict()

    def get_job(self, job_id):
        with self._lock:
            return self.store.load(job_id)

    def list_jobs(self):
        with self._lock:
            return self.store.list_records()

    def get_active_job(self):
        with self._lock:
            if self._active_job is None:
                return None

            if not is_active(self._active_job.status):
                return None

            return self._active_job.to_dict()

    def transition_job(self, job_id, next_status, error=None):
        from backend.job_states import is_terminal

        with self._lock:
            if self._active_job is None:
                raise ValueError("No active dataset job")

            if self._active_job.job_id != job_id:
                raise ValueError("Job is not the active dataset job")

            job = JobRecord.from_dict(
                self._active_job.to_dict()
            )

            job.transition(next_status)
            job.current_stage = job.status.value

            if error is not None:
                job.error = str(error)

            self.store.save(job)

            if is_terminal(job.status):
                self._active_job = None
            else:
                self._active_job = job

            return job.to_dict()

    def update_progress(
        self,
        job_id,
        progress,
        stage,
        processed_videos,
        exported_clips
    ):
        import math
        from backend.job_states import JobStatus
        from backend.job_record import utc_now

        with self._lock:
            if (
                self._active_job is None
                or self._active_job.job_id != job_id
            ):
                raise ValueError("Job is not active")

            if self._active_job.status != JobStatus.RUNNING:
                raise ValueError("Job is not running")

            job = JobRecord.from_dict(
                self._active_job.to_dict()
            )

            if (
                type(progress) not in (int, float)
                or not math.isfinite(progress)
                or not 0 <= progress <= 100
            ):
                raise ValueError("Invalid progress")

            if progress < job.progress:
                raise ValueError("Progress cannot decrease")

            if not isinstance(stage, str) or not stage.strip():
                raise ValueError("Invalid processing stage")

            if (
                type(processed_videos) is not int
                or not job.processed_videos <= processed_videos <= len(job.video_paths)
            ):
                raise ValueError("Invalid processed video count")

            if (
                type(exported_clips) is not int
                or exported_clips < job.exported_clips
            ):
                raise ValueError("Invalid exported clip count")

            job.progress = float(progress)
            job.current_stage = stage.strip()
            job.processed_videos = processed_videos
            job.exported_clips = exported_clips
            job.updated_at = utc_now()

            self.store.save(job)
            self._active_job = job

            return job.to_dict()

    def request_cancel(self, job_id):
        from backend.job_states import JobStatus

        with self._lock:
            if (
                self._active_job is None
                or self._active_job.job_id != job_id
            ):
                raise ValueError("Job is not active")

            status = self._active_job.status

            if status == JobStatus.QUEUED:
                return self.transition_job(
                    job_id, JobStatus.CANCELLED
                )

            if status == JobStatus.RUNNING:
                return self.transition_job(
                    job_id, JobStatus.CANCELLING
                )

            if status == JobStatus.CANCELLING:
                return self._active_job.to_dict()

            raise ValueError("Job cannot be cancelled")

    def create_validated_job(
        self,
        model_id,
        category,
        root_id,
        selected_paths
    ):
        from backend.job_validation import validate_job_request

        with self._lock:
            if (
                self._active_job is not None
                and is_active(self._active_job.status)
            ):
                raise JobBusyError(
                    "Another dataset job is currently active"
                )

            validated = validate_job_request(
                model_id,
                category,
                root_id,
                selected_paths
            )

            return self.create_job(
                model_id=validated["model_id"],
                category=validated["category"],
                video_paths=validated["video_paths"]
            )

    def complete_job(self, job_id, result):
        from pathlib import Path
        from backend.job_states import JobStatus

        with self._lock:
            if (
                self._active_job is None
                or self._active_job.job_id != job_id
            ):
                raise ValueError("Job is not active")

            if self._active_job.status != JobStatus.RUNNING:
                raise ValueError("Job is not running")

            status = JobStatus(result["status"])

            if status not in {
                JobStatus.COMPLETED,
                JobStatus.PARTIAL_SUCCESS,
                JobStatus.NO_EXPORTED_CLIPS
            }:
                raise ValueError("Invalid worker result status")

            exported = result["statistics"]["exported_clips"]

            if type(exported) is not int or exported < 0:
                raise ValueError("Invalid exported clip count")

            job = JobRecord.from_dict(
                self._active_job.to_dict()
            )

            if exported < job.exported_clips:
                raise ValueError("Exported clip count decreased")

            archive = result.get("archive")

            if status == JobStatus.NO_EXPORTED_CLIPS:
                if exported != 0 or archive is not None:
                    raise ValueError("Inconsistent empty dataset result")

                job.archive_path = None

            else:
                if exported == 0 or not isinstance(archive, dict):
                    raise ValueError("Missing dataset archive")

                archive_path = Path(archive["archive"]).resolve()

                if (
                    not archive_path.is_file()
                    or archive_path.suffix.lower() != ".zip"
                    or archive_path.stat().st_size == 0
                ):
                    raise ValueError("Invalid dataset archive")

                job.archive_path = str(archive_path)

            job.progress = 100.0
            job.processed_videos = len(job.video_paths)
            job.exported_clips = exported
            job.transition(status)
            job.current_stage = status.value

            self.store.save(job)
            self._active_job = None

            return job.to_dict()
