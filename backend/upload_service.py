from pathlib import Path, PureWindowsPath
from backend.storage import VIDEO_EXTENSIONS


def validate_upload_filename(filename):
    if not isinstance(filename, str) or not filename.strip():
        raise ValueError("Filename is empty")

    if "/" in filename or "\\" in filename:
        raise ValueError("Path separators are forbidden")

    if filename in {".", ".."}:
        raise ValueError("Invalid filename")

    if any(ord(char) < 32 for char in filename):
        raise ValueError("Invalid control character")

    if any(char in filename for char in '<>:"|?*'):
        raise ValueError("Invalid filename character")

    if filename.endswith((" ", ".")):
        raise ValueError("Invalid filename ending")

    if PureWindowsPath(filename).is_reserved():
        raise ValueError("Reserved filename")

    if len(filename.encode("utf-8")) > 240:
        raise ValueError("Filename is too long")

    if Path(filename).suffix.lower() not in VIDEO_EXTENSIONS:
        raise ValueError("Unsupported video format")

    return filename


def validate_upload_capacity(file_size):
    import shutil
    from backend.upload_config import (
        UPLOAD_ROOT,
        MAX_FILE_SIZE,
        MIN_FREE_DISK_SPACE
    )

    if type(file_size) is not int or file_size <= 0:
        raise ValueError("Invalid or empty file size")

    if file_size > MAX_FILE_SIZE:
        raise ValueError("File exceeds maximum allowed size")

    free_space = shutil.disk_usage(UPLOAD_ROOT).free

    if free_space - file_size < MIN_FREE_DISK_SPACE:
        raise ValueError("Insufficient disk space")

    return {
        "file_size_bytes": file_size,
        "free_disk_bytes": free_space,
        "remaining_disk_bytes": free_space - file_size,
        "validated": True
    }


def save_uploaded_video(file_object, filename):
    import shutil
    import uuid
    from backend.upload_config import (
        UPLOAD_ROOT,
        UPLOAD_CHUNK_SIZE,
        MAX_FILE_SIZE,
        MIN_FREE_DISK_SPACE
    )

    filename = validate_upload_filename(filename)

    upload_id = uuid.uuid4().hex
    upload_dir = UPLOAD_ROOT / upload_id
    upload_dir.mkdir(parents=True, exist_ok=False)

    import os

    storage_filename = (
        "video" + Path(filename).suffix.lower()
        if os.name == "nt"
        else filename
    )

    destination = upload_dir / storage_filename
    temporary = upload_dir / (storage_filename + ".part")

    total_bytes = 0

    try:
        with temporary.open("xb") as output:
            while True:
                chunk = file_object.read(UPLOAD_CHUNK_SIZE)

                if not chunk:
                    break

                total_bytes += len(chunk)

                if total_bytes > MAX_FILE_SIZE:
                    raise ValueError("File exceeds maximum allowed size")

                free_space = shutil.disk_usage(UPLOAD_ROOT).free

                if free_space - len(chunk) < MIN_FREE_DISK_SPACE:
                    raise ValueError("Insufficient disk space")

                output.write(chunk)

        if total_bytes == 0:
            raise ValueError("Uploaded file is empty")

        from src.video_integrity import validate_video_integrity

        integrity = validate_video_integrity(temporary)

        if not integrity["valid"]:
            raise ValueError(
                "Invalid video content: "
                + "; ".join(integrity["errors"])
            )

        temporary.rename(destination)

        return {
            "upload_id": upload_id,
            "filename": filename,
            "root_id": "uploads",
            "path": destination.relative_to(UPLOAD_ROOT).as_posix(),
            "size_bytes": total_bytes,
            "content_verified": True,
            "decoded_frames": integrity["decoded_frames"]
        }

    except BaseException:
        shutil.rmtree(upload_dir)
        raise


def save_multiple_videos(files):
    import subprocess
    from backend.upload_config import MAX_FILES_PER_UPLOAD

    files = list(files)

    if not files:
        raise ValueError("No videos selected")

    if len(files) > MAX_FILES_PER_UPLOAD:
        raise ValueError("Too many files selected")

    uploaded = []
    failed = []

    for file_object, filename in files:
        try:
            result = save_uploaded_video(
                file_object, filename
            )
            uploaded.append(result)

        except (ValueError, OSError, subprocess.TimeoutExpired) as error:
            failed.append({
                "filename": filename,
                "error": (
                    str(error)
                    if isinstance(error, ValueError)
                    else "Unable to process uploaded video"
                )
            })

    if not uploaded:
        status = "failed"
    elif failed:
        status = "partial_success"
    else:
        status = "completed"

    return {
        "status": status,
        "total_files": len(files),
        "successful_files": len(uploaded),
        "failed_files": len(failed),
        "uploaded": uploaded,
        "failed": failed
    }
