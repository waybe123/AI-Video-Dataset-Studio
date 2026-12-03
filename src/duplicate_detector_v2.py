from src.secure_video_capture import open_secure_capture
import cv2
import numpy as np
from pathlib import Path
from src.duplicate_detector import file_hash


def frame_signature(gray):
    gray = cv2.resize(
        gray, (32, 32),
        interpolation=cv2.INTER_AREA
    )

    gray = cv2.equalizeHist(gray)

    coefficients = cv2.dct(
        gray.astype(np.float32)
    )[:8, :8].flatten()[1:]

    bits = coefficients > np.median(coefficients)

    value = 0
    for bit in bits:
        value = (value << 1) | int(bit)

    return value


def frame_variants(frame):
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    height, width = gray.shape

    signatures = []

    for ratio in (1.0, 0.9, 0.8, 0.7):
        h = max(1, int(height * ratio))
        w = max(1, int(width * ratio))

        y = (height - h) // 2
        x = (width - w) // 2

        region = gray[y:y+h, x:x+w]

        signatures.append(frame_signature(region))
        signatures.append(
            frame_signature(cv2.flip(region, 1))
        )

    return signatures


def video_fingerprint_v2(video_path, sample_fps=2.0):
    path = Path(video_path)

    if not path.is_file():
        raise FileNotFoundError(str(path))

    if sample_fps <= 0:
        raise ValueError("Invalid sample FPS")

    cap = open_secure_capture(path)
    samples = []

    try:
        if not cap.isOpened():
            raise ValueError("Cannot open video")

        fps = cap.get(cv2.CAP_PROP_FPS)

        if not np.isfinite(fps) or fps <= 0:
            raise ValueError("Invalid video FPS")

        index = 0
        next_sample = 0.0

        while cap.grab():
            timestamp = index / fps

            if timestamp + 0.5 / fps >= next_sample:
                ok, frame = cap.retrieve()

                if not ok:
                    raise ValueError("Frame decoding failed")

                samples.append({
                    "time": round(timestamp, 6),
                    "hashes": frame_variants(frame)
                })

                next_sample += 1.0 / sample_fps

            index += 1

        if not samples:
            raise ValueError("Empty fingerprint")

    finally:
        cap.release()

    return {
        "filename": path.name,
        "sha256": file_hash(path),
        "duration": round(index / fps, 6),
        "sample_fps": sample_fps,
        "sample_count": len(samples),
        "samples": samples
    }


def frame_distance(first, second):
    return min(
        (a ^ b).bit_count()
        for a in first["hashes"]
        for b in second["hashes"]
    )


def compare_videos_v2(first, second):
    if first["sha256"] == second["sha256"]:
        return {
            "exact_duplicate": True,
            "similarity": 100.0,
            "coverage": 1.0,
            "matched_seconds": min(
                first["duration"], second["duration"]
            ),
            "offset_seconds": 0.0
        }

    if first["sample_fps"] != second["sample_fps"]:
        raise ValueError("Sample FPS mismatch")

    a = first["samples"]
    b = second["samples"]
    sample_fps = first["sample_fps"]

    if not a or not b:
        raise ValueError("Empty fingerprint")

    distances = np.array([
        [frame_distance(x, y) for y in b]
        for x in a
    ], dtype=np.float32)

    minimum = max(
        3, int(np.ceil(min(len(a), len(b)) * 0.6))
    )

    best = None

    for offset in range(-len(b) + 1, len(a)):
        start_a = max(0, offset)
        start_b = max(0, -offset)

        count = min(
            len(a) - start_a,
            len(b) - start_b
        )

        if count < minimum:
            continue

        indexes = np.arange(count)

        values = distances[
            start_a + indexes,
            start_b + indexes
        ]

        similarity = 100 * (
            1 - float(np.mean(values)) / 63
        )

        coverage = count / min(len(a), len(b))
        matched_ratio = float(np.mean(values <= 10))

        score = similarity * (
            0.8 + 0.2 * coverage
        )

        candidate = {
            "exact_duplicate": False,
            "similarity": round(similarity, 3),
            "coverage": round(coverage, 4),
            "matched_ratio": round(matched_ratio, 4),
            "matched_seconds": round(
                count / sample_fps, 3
            ),
            "offset_seconds": round(
                offset / sample_fps, 3
            ),
            "score": round(score, 3)
        }

        if best is None or candidate["score"] > best["score"]:
            best = candidate

    if best is None:
        return {
            "exact_duplicate": False,
            "similarity": 0.0,
            "coverage": 0.0,
            "matched_ratio": 0.0,
            "matched_seconds": 0.0,
            "offset_seconds": 0.0,
            "score": 0.0
        }

    return best


def find_temporal_overlap(first, second, max_distance=8,
                          min_seconds=2.0):

    if first["sample_fps"] != second["sample_fps"]:
        raise ValueError("Sample FPS mismatch")

    fps = first["sample_fps"]
    a = first["samples"]
    b = second["samples"]

    minimum = max(3, int(np.ceil(min_seconds * fps)))

    best = None
    best_score = 0.0

    for offset in range(-len(b) + 1, len(a)):

        start_a = max(0, offset)
        start_b = max(0, -offset)

        count = min(
            len(a) - start_a,
            len(b) - start_b
        )

        if count < minimum:
            continue

        run = []

        for i in range(count + 1):

            distance = (
                frame_distance(
                    a[start_a + i],
                    b[start_b + i]
                )
                if i < count else max_distance + 1
            )

            if distance <= max_distance:
                run.append(distance)
                continue

            if len(run) >= minimum:

                length = len(run)
                begin = i - length

                similarity = 100 * (
                    1 - float(np.mean(run)) / 63
                )

                score = length * similarity / 100

                if score > best_score:

                    best_score = score

                    seconds = min(
                        length / fps,
                        first["duration"],
                        second["duration"]
                    )

                    best = {
                        "overlap_detected": True,
                        "similarity": round(similarity, 3),
                        "matched_frames": length,
                        "matched_seconds": round(seconds, 3),
                        "coverage_first": round(
                            seconds / first["duration"], 4
                        ),
                        "coverage_second": round(
                            seconds / second["duration"], 4
                        ),
                        "start_first": a[
                            start_a + begin
                        ]["time"],
                        "start_second": b[
                            start_b + begin
                        ]["time"],
                        "offset_seconds": round(
                            offset / fps, 3
                        )
                    }

            run = []

    if best is None:
        return {
            "overlap_detected": False,
            "similarity": 0.0,
            "matched_frames": 0,
            "matched_seconds": 0.0,
            "coverage_first": 0.0,
            "coverage_second": 0.0
        }

    return best
