from src.secure_video_capture import open_secure_capture
import cv2
import numpy as np
from pathlib import Path


def analyze_noise(video_path, max_samples=24):
    path = Path(video_path)

    if not path.is_file():
        raise FileNotFoundError(str(path))

    cap = open_secure_capture(path)

    if not cap.isOpened():
        cap.release()
        raise ValueError("Cannot open video")

    scores = []
    coverage = []

    kernel = np.array([
        [1, -2, 1],
        [-2, 4, -2],
        [1, -2, 1]
    ], dtype=np.float32)

    try:
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

        if total <= 0:
            raise ValueError("Unknown frame count")

        indices = np.unique(
            np.linspace(
                0, total - 1,
                min(max_samples, total)
            ).astype(int)
        )

        for index in indices:
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(index))
            ok, frame = cap.read()

            if not ok:
                continue

            gray = cv2.cvtColor(
                frame, cv2.COLOR_BGR2GRAY
            ).astype(np.float32)

            smooth = cv2.GaussianBlur(
                gray, (7, 7), 1.5
            )

            gx = cv2.Sobel(
                smooth, cv2.CV_32F, 1, 0
            )

            gy = cv2.Sobel(
                smooth, cv2.CV_32F, 0, 1
            )

            gradient = cv2.magnitude(gx, gy)

            flat = (
                (gradient < 12) &
                (gray > 20) &
                (gray < 235)
            )

            ratio = float(np.mean(flat))

            if ratio < 0.02:
                continue

            residual = cv2.filter2D(
                gray, cv2.CV_32F, kernel
            )

            values = residual[flat]
            center = np.median(values)

            sigma = np.median(
                np.abs(values - center)
            ) / (0.67449 * 6.0)

            scores.append(float(sigma))
            coverage.append(ratio)

    finally:
        cap.release()

    return {
        "filename": path.name,
        "noise_sigma": round(
            float(np.median(scores)), 4
        ) if scores else None,
        "noise_p90": round(
            float(np.percentile(scores, 90)), 4
        ) if scores else None,
        "flat_region_ratio": round(
            float(np.mean(coverage)), 4
        ) if coverage else 0.0,
        "analyzed_samples": len(scores),
        "reliable": len(scores) >= 5
    }
