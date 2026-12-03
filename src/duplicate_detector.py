from src.secure_video_capture import open_secure_capture
import hashlib
import cv2
import imagehash
import numpy as np
from PIL import Image
from pathlib import Path


def file_hash(video_path):
    sha = hashlib.sha256()

    with open(video_path, "rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            sha.update(chunk)

    return sha.hexdigest()


def video_fingerprint(video_path, samples=16):
    path = Path(video_path)

    if not path.is_file():
        raise FileNotFoundError(str(path))

    cap = open_secure_capture(path)
    hashes = []

    try:
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

        if total <= 0:
            raise ValueError("Invalid frame count")

        positions = np.unique(
            np.linspace(0, total - 1, samples).astype(int)
        )

        for position in positions:
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(position))
            ret, frame = cap.read()

            if not ret:
                raise ValueError("Cannot decode sampled frame")

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            hashes.append(str(imagehash.phash(Image.fromarray(rgb))))

    finally:
        cap.release()

    return {
        "filename": path.name,
        "sha256": file_hash(path),
        "frame_hashes": hashes
    }


def compare_videos(first, second):
    if first["sha256"] == second["sha256"]:
        return {
            "exact_duplicate": True,
            "similarity": 100.0
        }

    a = first["frame_hashes"]
    b = second["frame_hashes"]

    count = min(len(a), len(b))

    if count == 0:
        raise ValueError("Empty fingerprints")

    distances = []

    for i, j in zip(
        np.linspace(0, len(a) - 1, count).astype(int),
        np.linspace(0, len(b) - 1, count).astype(int)
    ):
        distance = (
            imagehash.hex_to_hash(a[i])
            - imagehash.hex_to_hash(b[j])
        )
        distances.append(distance)

    similarity = 100 * (1 - np.mean(distances) / 64)

    return {
        "exact_duplicate": False,
        "similarity": round(float(similarity), 3)
    }
