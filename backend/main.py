from runtime_paths import PROJECT_ROOT, validate_windows_startup

validate_windows_startup()

from fastapi import FastAPI, Request
from starlette.concurrency import run_in_threadpool
from backend.upload_parser import parse_upload_files
from backend.lifecycle import backend_lifespan

app = FastAPI(
    title="AI Video Dataset Studio",
    description="AI-powered video training dataset preparation",
    version="0.1.0",
    lifespan=backend_lifespan
)


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "application": "AI Video Dataset Studio",
        "version": "0.1.0"
    }


@app.get("/", include_in_schema=False)
def root():
    from pathlib import Path
    from fastapi.responses import FileResponse
    from fastapi import HTTPException

    index = (
        PROJECT_ROOT
        / "frontend" / "dist" / "index.html"
    )

    if not index.is_file():
        raise HTTPException(
            status_code=503,
            detail="Frontend build is not available"
        )

    return FileResponse(
        index,
        media_type="text/html",
        headers={"Cache-Control": "no-cache"}
    )


@app.get("/api/system")
def system_information():
    import shutil
    from pathlib import Path
    from src.hardware_profile import detect_hardware

    project_root = PROJECT_ROOT

    hardware = detect_hardware()
    disk = shutil.disk_usage(project_root)

    return {
        "hardware": hardware,
        "storage": {
            "total_gib": round(disk.total / 1024**3, 2),
            "used_gib": round(disk.used / 1024**3, 2),
            "free_gib": round(disk.free / 1024**3, 2)
        }
    }


@app.get("/api/models")
def list_video_models():
    from src.model_profile_engine import ModelProfileEngine

    engine = ModelProfileEngine()

    return {
        "models": engine.list_models()
    }


@app.get("/api/models/{model_id}")
def get_video_model(model_id: str):
    from fastapi import HTTPException
    from src.model_profile_engine import ModelProfileEngine

    engine = ModelProfileEngine()

    try:
        profile = engine.get_profile(model_id)
    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        ) from error

    return {
        "id": model_id,
        "profile": profile
    }


@app.get("/api/categories")
def list_categories():
    return {
        "categories": [
            {"id": "automotive", "name": "Automotive"},
            {"id": "aviation", "name": "Aviation"},
            {"id": "marine", "name": "Marine"},
            {"id": "architecture", "name": "Architecture"},
            {"id": "nature", "name": "Nature"}
        ],
        "custom_categories_allowed": False
    }


@app.get("/api/storage/roots")
def get_storage_roots():
    from backend.storage import STORAGE_ROOTS

    return {
        "roots": [
            {
                "id": root_id,
                "name": root_id.capitalize(),
                "available": path.is_dir()
            }
            for root_id, path in STORAGE_ROOTS.items()
        ]
    }


@app.get("/api/storage/browse")
def browse_storage(root_id: str, path: str = ""):
    from fastapi import HTTPException
    from backend.storage import list_storage

    try:
        return list_storage(root_id, path)
    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Storage path not found"
        )
    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )
    except OSError:
        raise HTTPException(
            status_code=500,
            detail="Unable to read storage"
        )


def process_single_upload(file):
    import subprocess
    from fastapi import HTTPException
    from backend.upload_service import (
        validate_upload_filename,
        validate_upload_capacity,
        save_uploaded_video
    )

    try:
        filename = validate_upload_filename(file.filename)

        if file.size is not None:
            validate_upload_capacity(file.size)

        return save_uploaded_video(file.file, filename)

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    except subprocess.TimeoutExpired as error:
        raise HTTPException(
            status_code=422,
            detail="Video validation timed out"
        ) from error

    except OSError as error:
        raise HTTPException(
            status_code=500,
            detail="Unable to save uploaded video"
        ) from error

    finally:
        file.file.close()


def process_multiple_uploads(files):
    from fastapi import HTTPException
    from backend.upload_service import save_multiple_videos
    from backend.upload_config import MAX_FILES_PER_UPLOAD

    try:
        if not files:
            raise ValueError("No videos selected")

        if len(files) > MAX_FILES_PER_UPLOAD:
            raise ValueError("Too many files selected")

        return save_multiple_videos([
            (file.file, file.filename)
            for file in files
        ])

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    finally:
        for file in files:
            file.file.close()


@app.post("/api/uploads/video", status_code=201)
async def upload_video(request: Request):
    async with parse_upload_files(request) as files:
        return await run_in_threadpool(
            process_single_upload,
            files[0]
        )


@app.post("/api/uploads/videos")
async def upload_multiple_videos(request: Request):
    async with parse_upload_files(
        request,
        multiple=True
    ) as files:
        return await run_in_threadpool(
            process_multiple_uploads,
            files
        )


@app.middleware("http")
async def protect_upload_requests(request, call_next):
    from fastapi.responses import JSONResponse
    from backend.upload_guard import (
        upload_guard,
        UploadBusyError
    )

    upload_paths = {
        "/api/uploads/video",
        "/api/uploads/videos"
    }

    if (
        request.method == "POST"
        and request.url.path.rstrip("/") in upload_paths
    ):
        try:
            with upload_guard():
                return await call_next(request)

        except UploadBusyError:
            return JSONResponse(
                status_code=409,
                content={
                    "detail": "Another upload is currently in progress"
                }
            )

    return await call_next(request)


from backend.request_limits import UploadRequestLimitMiddleware

app.add_middleware(UploadRequestLimitMiddleware)


from pydantic import BaseModel, Field


class VideoSelectionRequest(BaseModel):
    root_id: str
    selected_paths: list[str] = Field(
        min_length=1,
        max_length=500
    )


@app.post("/api/storage/select")
def select_videos(request: VideoSelectionRequest):
    from fastapi import HTTPException
    from backend.video_selection import collect_selected_videos

    try:
        return collect_selected_videos(
            request.root_id,
            request.selected_paths
        )

    except FileNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        ) from error

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    except OSError as error:
        raise HTTPException(
            status_code=500,
            detail="Unable to read selected storage"
        ) from error


from backend.job_api import router as job_router

app.include_router(job_router)


from backend.csrf_middleware import CSRFMiddleware
from backend.auth_middleware import AuthenticationMiddleware

import os

app.add_middleware(CSRFMiddleware)

if os.name == "nt" and os.environ.get("DATASET_STUDIO_DESKTOP") == "1":
    from backend.local_access_middleware import LocalAccessMiddleware

    app.add_middleware(
        LocalAccessMiddleware,
        port=int(os.environ["DATASET_STUDIO_LOCAL_PORT"])
    )
else:
    app.add_middleware(AuthenticationMiddleware)


# Production frontend assets
from pathlib import Path
from fastapi.staticfiles import StaticFiles

FRONTEND_DIST = (
    PROJECT_ROOT
    / "frontend" / "dist"
)

if (FRONTEND_DIST / "assets").is_dir():
    app.mount(
        "/assets",
        StaticFiles(directory=FRONTEND_DIST / "assets"),
        name="frontend_assets"
    )
