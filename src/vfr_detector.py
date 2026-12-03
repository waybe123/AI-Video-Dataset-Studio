from src.video_security import (
    secure_input_options,
    validate_local_video_path
)
import json
import subprocess
from pathlib import Path
from statistics import median
from fractions import Fraction


def detect_vfr(video_path, probe_result=None):
    path = validate_local_video_path(video_path)

    if not path.is_file():
        raise FileNotFoundError(str(path))

    if probe_result is None:
        result = subprocess.run([
            "ffprobe", "-v", "error",
            *secure_input_options(),
            "-select_streams", "v:0",
            "-show_frames",
            "-show_streams",
            "-show_entries",
            "frame=best_effort_timestamp,duration,pkt_duration:stream=time_base",
            "-of", "json", str(path)
        ], capture_output=True, text=True,
            check=True, timeout=600)
    else:
        result = probe_result
        result.check_returncode()

    if result.stderr.strip():
        raise ValueError("Timestamp decoder errors")

    data = json.loads(result.stdout)

    time_base = float(
        Fraction(data["streams"][0]["time_base"])
    )

    frames = data.get("frames", [])

    timestamps = [
        int(frame["best_effort_timestamp"])
        for frame in frames
        if "best_effort_timestamp" in frame
    ]

    if len(timestamps) != len(frames):
        raise ValueError("Missing frame timestamps")

    if len(timestamps) < 3:
        raise ValueError("Insufficient frame timestamps")

    intervals = [
        (b - a) * time_base
        for a, b in zip(timestamps, timestamps[1:])
    ]

    typical_interval = median(intervals)

    average_interval = (
        (timestamps[-1] - timestamps[0])
        * time_base / (len(timestamps) - 1)
    )

    tolerance = max(
        time_base * 1.01,
        0.0001,
        average_interval * 0.01
    )

    irregular = sum(
        interval <= 0
        or abs(interval - average_interval) > tolerance
        for interval in intervals
    )

    max_drift = max(
        abs(
            (timestamp - timestamps[0]) * time_base
            - index * average_interval
        )
        for index, timestamp in enumerate(timestamps)
    )

    drift_tolerance = max(
        time_base * 2,
        average_interval * 0.1,
        0.0002
    )

    is_vfr = (
        irregular > 0
        or max_drift > drift_tolerance
    )

    first_timestamp = min(timestamps) * time_base
    last_timestamp = max(timestamps) * time_base

    last_index = timestamps.index(max(timestamps))
    last_frame = frames[last_index]

    last_duration = None
    duration_method = None

    for field in ("duration", "pkt_duration"):
        try:
            value = int(last_frame.get(field, 0))

            if value > 0:
                last_duration = value * time_base
                duration_method = field
                break

        except (ValueError, TypeError):
            continue

    if last_duration is None:
        positive_intervals = [
            value for value in intervals if value > 0
        ]

        if not positive_intervals:
            raise ValueError("Invalid frame timing")

        last_duration = median(positive_intervals)
        duration_method = "median_interval_estimate"

    decoded_duration = (
        last_timestamp - first_timestamp + last_duration
    )

    if decoded_duration <= 0:
        raise ValueError("Invalid decoded duration")

    return {
        "filename": path.name,
        "is_vfr": is_vfr,
        "total_frames": len(timestamps),
        "first_timestamp": round(first_timestamp, 9),
        "last_timestamp": round(last_timestamp, 9),
        "last_frame_duration": round(last_duration, 9),
        "decoded_duration": round(decoded_duration, 9),
        "duration_method": duration_method,
        "duration_estimated": (
            duration_method == "median_interval_estimate"
        ),
        "irregular_intervals": irregular,
        "irregular_ratio": round(
            irregular / len(intervals), 6
        ),
        "min_interval": round(min(intervals), 6),
        "max_interval": round(max(intervals), 6),
        "median_interval": round(typical_interval, 6),
        "average_interval": round(average_interval, 9),
        "time_base": time_base,
        "tolerance": tolerance,
        "max_timestamp_drift": round(max_drift, 9),
        "drift_tolerance": drift_tolerance
    }
