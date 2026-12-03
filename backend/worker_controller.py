from threading import RLock

from backend.job_states import JobStatus
from backend.worker_config import create_worker_config
from backend.worker_process import start_worker, stop_worker
from backend.worker_protocol import parse_worker_event
from backend.worker_result import validate_worker_result


class WorkerController:
    def __init__(self, manager):
        self.manager = manager
        self._lock = RLock()
        self._process = None
        self._job_id = None
        self._config_path = None
        self._result = None
        self._error = None
        self._started = False

    def handle_event(self, job_id, event):
        with self._lock:
            if job_id != self._job_id:
                raise ValueError("Worker job ID mismatch")

            event_type = event["type"]
            payload = event["payload"]

            if event_type == "started":
                if payload.get("job_id") != job_id:
                    raise ValueError("Invalid worker identity")

                if self._started:
                    raise ValueError("Duplicate worker start event")

                self._started = True

            elif event_type == "progress":
                if not self._started or self._result is not None:
                    raise ValueError("Unexpected progress event")

                active = self.manager.get_active_job()

                if active is None or active["job_id"] != job_id:
                    raise ValueError("Worker job is not active")

                if active["status"] == "cancelling":
                    return

                self.manager.update_progress(
                    job_id=job_id,
                    progress=payload["progress"],
                    stage=payload["stage"],
                    processed_videos=payload["processed_videos"],
                    exported_clips=payload["exported_clips"]
                )

            elif event_type == "result":
                if not self._started or self._result is not None:
                    raise ValueError("Unexpected worker result")

                self._result = validate_worker_result(
                    payload,
                    self._config_path.parent / "output"
                )

            elif event_type == "error":
                self._error = str(
                    payload.get("message", "Unknown worker error")
                )

            else:
                raise ValueError("Unsupported worker event")

    def start(self, job_id):
        from threading import Thread

        with self._lock:
            if self._process is not None:
                raise RuntimeError("Worker is already assigned")

            job = self.manager.get_active_job()

            if job is None or job["job_id"] != job_id:
                raise ValueError("Job is not active")

            if job["status"] != "queued":
                raise ValueError("Job is not queued")

            self._job_id = job_id
            self._result = None
            self._error = None
            self._started = False
            self._config_path = None

            try:
                self._config_path = create_worker_config(
                    job,
                    root=self.manager.store.root
                )

                self.manager.transition_job(
                    job_id, JobStatus.RUNNING
                )

                self._process = start_worker(
                    self._config_path
                )

                self._monitor_thread = Thread(
                    target=self._monitor,
                    args=(job_id, self._process),
                    name=f"dataset-worker-{job_id}",
                    daemon=True
                )

                self._monitor_thread.start()

            except Exception as error:
                if self._process is not None:
                    stop_worker(self._process)
                    self._process.stdout.close()

                self.manager.transition_job(
                    job_id,
                    JobStatus.FAILED,
                    error=str(error)
                )

                self._process = None
                self._job_id = None
                self._config_path = None

                raise

            return self.manager.get_job(job_id)

    def _monitor(self, job_id, process):
        failure = None

        try:
            log_path = self._config_path.parent / "worker.log"

            with log_path.open("w", encoding="utf-8") as log:
                for line in process.stdout:
                    log.write(line)
                    log.flush()

                    event = parse_worker_event(line)

                    if event is not None:
                        self.handle_event(job_id, event)

            return_code = process.wait()

            if return_code != 0:
                failure = self._error or (
                    f"Worker exited with code {return_code}"
                )

        except Exception as error:
            failure = str(error)

            try:
                stop_worker(process)
            except Exception as stop_error:
                self._error = (
                    f"{failure}; stop failed: {stop_error}"
                )
                return

        finally:
            process.stdout.close()

        with self._lock:
            if process.poll() is None:
                return

            active = self.manager.get_active_job()

            if active is None or active["job_id"] != job_id:
                return

            try:
                if active["status"] == "cancelling":
                    self.manager.transition_job(
                        job_id, JobStatus.CANCELLED
                    )

                elif failure or self._error:
                    self.manager.transition_job(
                        job_id,
                        JobStatus.FAILED,
                        error=failure or self._error
                    )

                elif self._result is None:
                    self.manager.transition_job(
                        job_id,
                        JobStatus.FAILED,
                        error="Worker finished without a result"
                    )

                else:
                    self.manager.complete_job(
                        job_id, self._result
                    )

            except Exception as error:
                self.manager.transition_job(
                    job_id,
                    JobStatus.FAILED,
                    error=str(error)
                )

            from backend.worker_cleanup import cleanup_worker_output
            import json

            try:
                final = self.manager.get_job(job_id)

                cleanup = cleanup_worker_output(
                    self._config_path,
                    final["status"]
                )

                cleanup_path = (
                    self._config_path.parent / "cleanup.json"
                )

                cleanup_path.write_text(
                    json.dumps(cleanup, indent=2),
                    encoding="utf-8"
                )

            except Exception as cleanup_error:
                print(
                    f"Worker cleanup error: {cleanup_error}",
                    flush=True
                )

            finally:
                self._process = None
                self._job_id = None
                self._config_path = None

    def cancel(self, job_id):
        with self._lock:
            active = self.manager.get_active_job()

            if active is None or active["job_id"] != job_id:
                raise ValueError("Job is not active")

            if active["status"] == "queued":
                return self.manager.request_cancel(job_id)

            if self._job_id != job_id or self._process is None:
                raise RuntimeError("Worker process is unavailable")

            self.manager.request_cancel(job_id)

            stop_worker(self._process)

            return self.manager.get_job(job_id)

    def wait(self, timeout=None):
        with self._lock:
            thread = getattr(self, "_monitor_thread", None)

        if thread is None:
            return True

        thread.join(timeout=timeout)

        return not thread.is_alive()

    def is_running(self):
        with self._lock:
            return self._process is not None
