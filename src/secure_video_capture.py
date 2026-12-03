import os
import cv2

from src.video_security import (
    ALLOWED_DEMUXERS,
    validate_local_video_path
)


def configure_capture_security():
    os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = (
        "protocol_whitelist;file"
        "|format_whitelist;" + ALLOWED_DEMUXERS
    )


def open_secure_capture(video_path):
    path = validate_local_video_path(video_path)

    configure_capture_security()

    capture = cv2.VideoCapture(
        str(path),
        cv2.CAP_FFMPEG
    )

    if not capture.isOpened():
        capture.release()
        raise ValueError("Cannot securely open video")

    return capture
