import shutil
import tempfile
from pathlib import Path

from backend.upload_config import (
    UPLOAD_ROOT,
    MIN_FREE_DISK_SPACE
)


def validate_upload_disk_capacity(request_bytes):
    if type(request_bytes) is not int or request_bytes < 0:
        raise ValueError("Invalid request size")

    temporary = Path(tempfile.gettempdir()).resolve()
    destination = UPLOAD_ROOT.resolve()

    while not destination.exists():
        destination = destination.parent

    temp_free = shutil.disk_usage(temporary).free
    dest_free = shutil.disk_usage(destination).free

    same_device = (
        temporary.stat().st_dev == destination.stat().st_dev
    )

    if same_device:
        required = request_bytes * 2 + MIN_FREE_DISK_SPACE

        if min(temp_free, dest_free) < required:
            raise OSError("Insufficient disk space for upload")

    else:
        required = request_bytes + MIN_FREE_DISK_SPACE

        if temp_free < required:
            raise OSError("Insufficient temporary disk space")

        if dest_free < required:
            raise OSError("Insufficient upload disk space")

    return {
        "same_device": same_device,
        "temporary_free_bytes": temp_free,
        "destination_free_bytes": dest_free,
        "required_bytes": required
    }


def validate_stream_disk_capacity(incoming_bytes):
    if type(incoming_bytes) is not int or incoming_bytes < 0:
        raise ValueError("Invalid incoming size")

    temporary = Path(tempfile.gettempdir()).resolve()
    destination = UPLOAD_ROOT.resolve()

    while not destination.exists():
        destination = destination.parent

    required = MIN_FREE_DISK_SPACE + incoming_bytes

    if shutil.disk_usage(temporary).free < required:
        raise OSError("Temporary disk reserve exhausted")

    if shutil.disk_usage(destination).free < required:
        raise OSError("Upload disk reserve exhausted")
