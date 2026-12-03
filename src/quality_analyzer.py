from src.secure_video_capture import open_secure_capture
import cv2
import numpy as np
from pathlib import Path


def analyze_quality(video_path):
    path = Path(video_path)

    if not path.is_file():
        raise FileNotFoundError(str(path))

    cap = open_secure_capture(path)

    blur_scores = []
    brightness_scores = []
    contrast_scores = []
    motion_scores = []

    previous = None
    frame_count = 0

    try:
        while True:
            ret, frame = cap.read()

            if not ret:
                break

            frame_count += 1

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            gray = cv2.resize(gray, (320, 320))

            blur_scores.append(
                cv2.Laplacian(gray, cv2.CV_64F).var()
            )

            brightness_scores.append(gray.mean())
            contrast_scores.append(gray.std())

            if previous is not None:
                difference = cv2.absdiff(previous, gray)
                motion_scores.append(difference.mean())

            previous = gray

    finally:
        cap.release()

    if frame_count == 0:
        raise ValueError("No readable frames")

    return {
        "filename": path.name,
        "decoded_frames": frame_count,
        "sharpness": round(float(np.mean(blur_scores)), 3),
        "brightness": round(float(np.mean(brightness_scores)), 3),
        "contrast": round(float(np.mean(contrast_scores)), 3),
        "motion": round(float(np.mean(motion_scores)), 3)
        if motion_scores else 0.0
    }
