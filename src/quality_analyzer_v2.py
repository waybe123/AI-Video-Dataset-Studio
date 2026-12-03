from src.secure_video_capture import open_secure_capture
import cv2
import numpy as np
from pathlib import Path
from src.noise_analyzer_v2 import analyze_noise_v2


def analyze_quality_v2(video_path):
    path = Path(video_path)

    if not path.is_file():
        raise FileNotFoundError(str(path))

    cap = open_secure_capture(path)

    if not cap.isOpened():
        cap.release()
        raise ValueError("Cannot open video")

    fps = cap.get(cv2.CAP_PROP_FPS)

    metrics = {
        "sharpness": [],
        "brightness": [],
        "contrast": [],
        "motion": [],
        "dark_pixels": [],
        "bright_pixels": [],
        "noise": [],
        "border_ratio": []
    }

    previous = None
    frame_count = 0
    black_frames = 0
    frozen_frames = 0
    frozen_run = 0
    longest_frozen_run = 0

    try:
        while True:
            ok, frame = cap.read()

            if not ok:
                break

            frame_count += 1

            gray = cv2.cvtColor(
                frame, cv2.COLOR_BGR2GRAY
            )

            h, w = gray.shape
            scale = min(1.0, 640 / max(h, w))

            gray = cv2.resize(
                gray,
                (max(1, round(w * scale)),
                 max(1, round(h * scale))),
                interpolation=cv2.INTER_AREA
            )

            smooth = cv2.GaussianBlur(gray, (3, 3), 0)

            metrics["sharpness"].append(
                cv2.Laplacian(smooth, cv2.CV_64F).var()
            )

            metrics["brightness"].append(gray.mean())
            metrics["contrast"].append(gray.std())

            dark = float(np.mean(gray <= 20))
            bright = float(np.mean(gray >= 235))

            metrics["dark_pixels"].append(dark)
            metrics["bright_pixels"].append(bright)

            is_black = np.mean(gray <= 12) >= 0.98
            if is_black:
                black_frames += 1

            residual = np.abs(
                gray.astype(np.float32)
                - smooth.astype(np.float32)
            )

            gx = cv2.Sobel(smooth, cv2.CV_32F, 1, 0)
            gy = cv2.Sobel(smooth, cv2.CV_32F, 0, 1)

            gradient = np.sqrt(gx * gx + gy * gy)
            flat = gradient < 12

            noise = (
                float(np.median(residual[flat]))
                if np.any(flat) else 0.0
            )

            metrics["noise"].append(noise)

            rows = np.mean(gray <= 16, axis=1) >= 0.98
            cols = np.mean(gray <= 16, axis=0) >= 0.98

            def edge_count(values):
                count = 0
                for value in values:
                    if not value:
                        break
                    count += 1
                return count

            gh, gw = gray.shape

            top = edge_count(rows)
            bottom = edge_count(rows[::-1])
            left = edge_count(cols)
            right = edge_count(cols[::-1])

            inner_h = max(0, gh - top - bottom)
            inner_w = max(0, gw - left - right)

            border = 1 - (
                inner_h * inner_w / (gh * gw)
            )

            if not is_black:
                metrics["border_ratio"].append(border)

            if previous is not None:
                motion = float(
                    cv2.absdiff(previous, gray).mean()
                )

                metrics["motion"].append(motion)

                if motion < 0.15:
                    frozen_frames += 1
                    frozen_run += 1
                    longest_frozen_run = max(
                        longest_frozen_run, frozen_run
                    )
                else:
                    frozen_run = 0

            previous = gray

    finally:
        cap.release()

    if frame_count == 0:
        raise ValueError("No readable frames")

    result = {
        "filename": path.name,
        "decoded_frames": frame_count,
        "fps": round(float(fps), 3),
        "black_frame_ratio": round(
            black_frames / frame_count, 4
        ),
        "frozen_frame_ratio": round(
            frozen_frames / max(1, frame_count - 1), 4
        ),
        "longest_freeze_seconds": round(
            longest_frozen_run / fps, 3
        ) if fps > 0 else None
    }

    for name, values in metrics.items():
        if not values:
            values = [0.0]

        result[name] = round(float(np.mean(values)), 4)

        result[name + "_p10"] = round(
            float(np.percentile(values, 10)), 4
        )

        result[name + "_p90"] = round(
            float(np.percentile(values, 90)), 4
        )

    noise_result = analyze_noise_v2(
        path, max_samples=8
    )

    result["legacy_noise"] = result["noise"]
    result["noise_sigma"] = noise_result["noise_sigma"]
    result["noise_p90"] = noise_result["noise_p90"]
    result["noise_max"] = noise_result["noise_max"]
    result["noise_reliable"] = noise_result["reliable"]
    result["noise_samples"] = noise_result["analyzed_samples"]

    return result
