from src.secure_video_capture import open_secure_capture
import cv2
import numpy as np
from pathlib import Path


def analyze_noise_v2(video_path, max_samples=16):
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

        indices = set(np.linspace(
            0, total - 1,
            min(max_samples, total)
        ).astype(int).tolist())

        for index in range(total):
            if not cap.grab():
                break

            if index not in indices:
                continue

            ok, frame = cap.retrieve()

            if not ok:
                continue

            gray = cv2.cvtColor(
                frame, cv2.COLOR_BGR2GRAY
            ).astype(np.float32)

            smooth = cv2.GaussianBlur(
                gray, (7, 7), 1.5
            )

            gx = cv2.Sobel(smooth, cv2.CV_32F, 1, 0)
            gy = cv2.Sobel(smooth, cv2.CV_32F, 0, 1)

            gradient = cv2.magnitude(gx, gy)

            residual = cv2.filter2D(
                gray, cv2.CV_32F, kernel
            )

            h, w = gray.shape
            block_scores = []

            for y in range(0, h - 31, 32):
                for x in range(0, w - 31, 32):
                    region = np.s_[y:y+32, x:x+32]

                    pixels = gray[region]
                    gradients = gradient[region]

                    valid = (
                        (gradients < 16) &
                        (pixels > 20) &
                        (pixels < 235)
                    )

                    if np.mean(valid) < 0.5:
                        continue

                    values = residual[region][valid]
                    center = np.median(values)

                    sigma = np.median(
                        np.abs(values - center)
                    ) / (0.67449 * 6.0)

                    block_scores.append(float(sigma))

            if len(block_scores) < 8:
                continue

            scores.append(float(
                np.percentile(block_scores, 75)
            ))

            coverage.append(len(block_scores))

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
        "noise_max": round(
            float(np.max(scores)), 4
        ) if scores else None,
        "average_valid_blocks": round(
            float(np.mean(coverage)), 2
        ) if coverage else 0,
        "analyzed_samples": len(scores),
        "reliable": len(scores) >= 5
    }
