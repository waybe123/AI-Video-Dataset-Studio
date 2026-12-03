from contextlib import asynccontextmanager

from fastapi import HTTPException, Request
from starlette.datastructures import UploadFile

from backend.upload_config import MAX_FILES_PER_UPLOAD


@asynccontextmanager
async def parse_upload_files(
    request: Request,
    multiple: bool = False
):
    max_files = MAX_FILES_PER_UPLOAD if multiple else 1
    field_name = "files" if multiple else "file"

    content_type = (
        request.headers.get("content-type", "")
        .split(";", 1)[0]
        .strip()
        .lower()
    )

    if content_type != "multipart/form-data":
        raise HTTPException(
            status_code=415,
            detail="Multipart form data required"
        )

    async with request.form(
        max_files=max_files,
        max_fields=0,
        max_part_size=1024 * 1024
    ) as form:

        items = form.multi_items()

        if not items:
            raise HTTPException(
                status_code=400,
                detail="No videos selected"
            )

        files = []

        for name, value in items:
            if name != field_name or not isinstance(value, UploadFile):
                raise HTTPException(
                    status_code=400,
                    detail="Invalid upload field"
                )

            files.append(value)

        yield files
