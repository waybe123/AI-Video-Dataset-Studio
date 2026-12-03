from pathlib import Path
import cv2
from scenedetect import SceneManager, AdaptiveDetector, HistogramDetector
from scenedetect.backends.opencv import VideoCaptureAdapter
from src.secure_video_capture import open_secure_capture
from src.video_security import validate_local_video_path


def secure_detect(video_path, detector, start_in_scene=False):
    capture = open_secure_capture(video_path)

    try:
        capture.set(cv2.CAP_PROP_ORIENTATION_AUTO, 1.0)

        video = VideoCaptureAdapter(capture)
        manager = SceneManager()
        manager.add_detector(detector)

        manager.detect_scenes(
            video=video,
            show_progress=False
        )

        return manager.get_scene_list(
            start_in_scene=start_in_scene
        )
    finally:
        capture.release()



def detect_scenes(video_path, threshold=2.0):
    path = validate_local_video_path(video_path)

    if not path.is_file():
        raise FileNotFoundError(str(path))

    adaptive = secure_detect(
        str(path),
        AdaptiveDetector(
            adaptive_threshold=threshold,
            min_scene_len=1,
            window_width=3,
            min_content_val=15.0
        ),
        start_in_scene=True
    )

    histogram = secure_detect(
        str(path),
        HistogramDetector(
            threshold=0.2,
            bins=256,
            min_scene_len=1
        ),
        start_in_scene=True
    )

    if not adaptive or not histogram:
        raise ValueError("Scene detection returned no results")

    if adaptive[-1][1].get_frames() != histogram[-1][1].get_frames():
        raise ValueError("Scene detector frame count mismatch")

    histogram_cuts = [
        start.get_seconds()
        for start, end in histogram[1:]
    ]

    confirmed = [
        start
        for start, end in adaptive[1:]
        if any(
            abs(start.get_seconds() - h) <= 0.05
            for h in histogram_cuts
        )
    ]

    boundaries = [
        adaptive[0][0],
        *confirmed,
        adaptive[-1][1]
    ]

    results = []

    for index, (start, end) in enumerate(
        zip(boundaries, boundaries[1:]), 1
    ):
        results.append({
            "scene_id": index,
            "start_frame": start.get_frames(),
            "end_frame": end.get_frames(),
            "start_time": start.get_seconds(),
            "end_time": end.get_seconds(),
            "duration": end.get_seconds() - start.get_seconds()
        })

    return results
