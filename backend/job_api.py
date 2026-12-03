from threading import RLock

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.job_manager import JobManager, JobBusyError
from backend.worker_controller import WorkerController


router = APIRouter(
    prefix="/api/jobs",
    tags=["Dataset Jobs"]
)

manager = JobManager()
controller = WorkerController(manager)

request_lock = RLock()


class CreateJobRequest(BaseModel):
    model_id: str
    category: str
    root_id: str
    selected_paths: list[str] = Field(
        min_length=1,
        max_length=500
    )


@router.post("", status_code=201)
def create_dataset_job(request: CreateJobRequest):
    with request_lock:
        try:
            if controller.is_running():
                raise JobBusyError(
                    "Another dataset job is currently active"
                )

            job = manager.create_validated_job(
                model_id=request.model_id,
                category=request.category,
                root_id=request.root_id,
                selected_paths=request.selected_paths
            )

            return controller.start(job["job_id"])

        except JobBusyError as error:
            raise HTTPException(
                status_code=409,
                detail=str(error)
            ) from error

        except FileNotFoundError as error:
            raise HTTPException(
                status_code=404,
                detail="Selected video or folder not found"
            ) from error

        except ValueError as error:
            raise HTTPException(
                status_code=400,
                detail=str(error)
            ) from error

        except Exception as error:
            raise HTTPException(
                status_code=500,
                detail="Unable to start dataset job"
            ) from error


@router.get("")
def list_dataset_jobs():
    return manager.list_jobs()


@router.get("/active")
def get_active_dataset_job():
    return {
        "job": manager.get_active_job()
    }


@router.get("/{job_id}")
def get_dataset_job(job_id: str):
    try:
        return manager.get_job(job_id)

    except FileNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail="Dataset job not found"
        ) from error

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error


@router.post("/{job_id}/cancel")
def cancel_dataset_job(job_id: str):
    with request_lock:
        try:
            job = manager.get_job(job_id)

            if job["status"] not in {
                "queued", "running", "cancelling"
            }:
                raise HTTPException(
                    status_code=409,
                    detail="Job is no longer active"
                )

            return controller.cancel(job_id)

        except FileNotFoundError as error:
            raise HTTPException(
                status_code=404,
                detail="Dataset job not found"
            ) from error

        except ValueError as error:
            raise HTTPException(
                status_code=400,
                detail=str(error)
            ) from error

        except RuntimeError as error:
            raise HTTPException(
                status_code=500,
                detail="Unable to cancel worker"
            ) from error


@router.get("/{job_id}/download")
def download_dataset(job_id: str):
    from pathlib import Path
    from fastapi.responses import FileResponse

    try:
        job = manager.get_job(job_id)

    except FileNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail="Dataset job not found"
        ) from error

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    if job["status"] not in {
        "completed", "partial_success"
    } or not job["archive_path"]:
        raise HTTPException(
            status_code=409,
            detail="Dataset archive is not ready"
        )

    output_dir = (
        Path(manager.store.root)
        / "workers"
        / job_id
        / "output"
    ).resolve()

    archive = Path(job["archive_path"]).resolve()

    if (
        not archive.is_relative_to(output_dir)
        or archive.suffix.lower() != ".zip"
        or not archive.is_file()
    ):
        raise HTTPException(
            status_code=404,
            detail="Dataset archive not found"
        )

    return FileResponse(
        path=archive,
        media_type="application/zip",
        filename=f'{job["model_id"]}_{job["category"]}_{job_id[:8]}.zip'
    )
