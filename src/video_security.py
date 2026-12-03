from pathlib import Path


ALLOWED_DEMUXERS = (
    "mov,mp4,m4a,3gp,3g2,mj2,"
    "matroska,webm,avi"
)

ALLOWED_EXTENSIONS = {
    ".mp4",
    ".mov",
    ".mkv",
    ".avi",
    ".webm"
}


def validate_local_video_path(video_path):
    path = Path(video_path).resolve(strict=True)

    if not path.is_file():
        raise ValueError("Input must be a local video file")

    suffix = path.suffix.lower()

    if suffix == ".part":
        suffix = Path(path.stem).suffix.lower()

    if suffix not in ALLOWED_EXTENSIONS:
        raise ValueError("Unsupported video extension")

    return path


def secure_input_options():
    return [
        "-protocol_whitelist", "file",
        "-format_whitelist", ALLOWED_DEMUXERS
    ]
