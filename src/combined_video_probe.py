import subprocess
from pathlib import Path
from src.video_security import (
    secure_input_options,
    validate_local_video_path
)

from src.video_integrity import validate_video_integrity
from src.vfr_detector import detect_vfr


def analyze_video(video_path, timeout=600):
    source = validate_local_video_path(video_path)

    if not source.is_file():
        raise FileNotFoundError(str(source))

    result = subprocess.run([
        "ffprobe", "-v", "error",
                *secure_input_options(),
        "-select_streams", "v:0",
        "-count_frames",
        "-show_frames",
        "-show_streams",
        "-show_entries",
        "frame=best_effort_timestamp,duration,pkt_duration:stream=time_base,nb_frames,nb_read_frames",
        "-of", "json",
        str(source)
    ], capture_output=True, text=True, timeout=timeout)

    integrity = validate_video_integrity(
        source,
        probe_result=result
    )

    if not integrity["valid"]:
        return {
            "filename": source.name,
            "valid": False,
            "integrity": integrity,
            "timing": None,
            "probe_calls": 1
        }

    timing = detect_vfr(
        source,
        probe_result=result
    )

    if timing["total_frames"] != integrity["decoded_frames"]:
        raise ValueError(
            "Decoded frame and timestamp count mismatch"
        )

    return {
        "filename": source.name,
        "valid": True,
        "integrity": integrity,
        "timing": timing,
        "probe_calls": 1
    }
