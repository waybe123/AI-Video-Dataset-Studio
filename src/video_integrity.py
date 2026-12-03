import subprocess
import json
from pathlib import Path
from src.video_security import (
    secure_input_options,
    validate_local_video_path
)


def validate_video_integrity(video_path, timeout=600, probe_result=None):
    source = validate_local_video_path(video_path)

    if not source.is_file():
        raise FileNotFoundError(str(source))

    if probe_result is None:
        result = subprocess.run(
            [
                "ffprobe", "-v", "error",
                *secure_input_options(),
                "-select_streams", "v:0",
                "-count_frames",
                "-show_streams",
                "-of", "json",
                str(source)
            ],
            capture_output=True,
            text=True,
            timeout=timeout
        )
    else:
        result = probe_result

    errors = []
    declared = None
    decoded = 0

    if result.returncode != 0:
        errors.append("FFprobe failed")

    if result.stderr.strip():
        errors.append("Decoder errors detected")

    try:
        streams = json.loads(result.stdout).get("streams", [])

        if not streams:
            errors.append("No video stream found")
        else:
            stream = streams[0]

            value = stream.get("nb_frames")
            if value not in (None, "N/A"):
                declared = int(value)

            value = stream.get("nb_read_frames")
            if value not in (None, "N/A"):
                decoded = int(value)

    except (ValueError, TypeError, KeyError):
        errors.append("Invalid probe response")

    if decoded <= 0:
        errors.append("No decodable frames")

    if declared is not None and declared != decoded:
        errors.append(
            f"Frame count mismatch: {declared} != {decoded}"
        )

    return {
        "filename": source.name,
        "valid": not errors,
        "declared_frames": declared,
        "decoded_frames": decoded,
        "errors": errors,
        "decoder_log": result.stderr[:2000]
    }
