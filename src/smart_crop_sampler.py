from src.secure_video_capture import open_secure_capture
import cv2
import math
from pathlib import Path


def sample_clip(
    video_path,
    start_time,
    duration,
    detector,
    category,
    sample_fps=2,
    max_samples=16
):
    source = Path(video_path)

    if not source.is_file():
        raise FileNotFoundError(str(source))

    if not all(math.isfinite(v) for v in (
        start_time, duration, sample_fps
    )):
        raise ValueError("Invalid sampling parameters")

    if (
        start_time < 0
        or duration <= 0
        or sample_fps <= 0
        or max_samples < 1
    ):
        raise ValueError("Invalid sampling parameters")

    count = min(
        max_samples,
        max(1, math.ceil(duration * sample_fps))
    )

    timestamps = [
        start_time + duration * (i + 0.5) / count
        for i in range(count)
    ]

    cap = open_secure_capture(source)

    if not cap.isOpened():
        cap.release()
        raise RuntimeError("Cannot open source video")

    samples = []
    errors = []

    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(
            cap.get(cv2.CAP_PROP_FRAME_COUNT)
        )

        if not math.isfinite(fps) or fps <= 0:
            raise ValueError("Invalid source FPS")

        if total_frames <= 0:
            raise ValueError("Invalid frame count")

        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

        used_frames = set()

        for timestamp in timestamps:
            index = int(timestamp * fps)

            if index >= total_frames:
                errors.append({
                    "timestamp": timestamp,
                    "error": "Timestamp outside video"
                })
                continue

            if index in used_frames:
                continue

            used_frames.add(index)

            try:
                current = int(
                    cap.get(cv2.CAP_PROP_POS_FRAMES)
                )

                sequential_ok = False

                if (
                    samples
                    and 0 <= index - current <= fps * 2
                ):
                    sequential_ok = True

                    while current < index:
                        if not cap.grab():
                            sequential_ok = False
                            break

                        current += 1

                    if sequential_ok:
                        sequential_ok = (
                            int(cap.get(
                                cv2.CAP_PROP_POS_FRAMES
                            )) == index
                        )

                if not sequential_ok:
                    if not cap.set(
                        cv2.CAP_PROP_POS_FRAMES, index
                    ):
                        raise RuntimeError("Frame seek failed")

                ok, frame = cap.read()

                if not ok and sequential_ok:
                    if cap.set(
                        cv2.CAP_PROP_POS_FRAMES, index
                    ):
                        ok, frame = cap.read()

                if not ok:
                    raise RuntimeError("Frame read failed")

                actual_index = int(
                    cap.get(cv2.CAP_PROP_POS_FRAMES)
                ) - 1

                actual_time = actual_index / fps

                if not (
                    start_time <= actual_time
                    < start_time + duration
                ):
                    raise ValueError(
                        "Sample outside clip boundaries"
                    )

                result = detector.detect(frame, category)

                if (
                    result["width"] != width
                    or result["height"] != height
                ):
                    raise ValueError(
                        "Frame dimensions changed"
                    )

                samples.append({
                    "timestamp": round(actual_time, 6),
                    "frame_index": actual_index,
                    "detections": result["detections"],
                    "raw_detections": result["raw_detections"],
                    "filtered_detections": result[
                        "filtered_detections"
                    ]
                })

            except Exception as error:
                errors.append({
                    "timestamp": timestamp,
                    "frame_index": index,
                    "error": str(error)
                })

    finally:
        cap.release()

    return {
        "filename": source.name,
        "category": category,
        "width": width,
        "height": height,
        "source_fps": fps,
        "start_time": start_time,
        "duration": duration,
        "requested_samples": count,
        "successful_samples": len(samples),
        "failed_samples": len(errors),
        "samples": samples,
        "errors": errors,
        "sampling_coverage": round(
            len(samples) / count, 6
        )
    }
