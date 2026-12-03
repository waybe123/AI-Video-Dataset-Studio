from src.video_security import (
    secure_input_options,
    validate_local_video_path
)
import json
import subprocess
from pathlib import Path
from fractions import Fraction



def inspect_advanced_metadata(stream):
    width = int(stream["width"])
    height = int(stream["height"])

    rotation = stream.get("tags", {}).get("rotate", 0)

    for side_data in stream.get("side_data_list", []):
        if "rotation" in side_data:
            rotation = side_data["rotation"]
            break

    rotation = float(rotation) % 360

    sar_raw = stream.get("sample_aspect_ratio", "1:1")

    try:
        sar = Fraction(sar_raw.replace(":", "/"))
        if sar <= 0:
            sar = Fraction(1, 1)
    except (ValueError, ZeroDivisionError, AttributeError):
        sar = Fraction(1, 1)

    display_width = max(1, round(width * sar))
    display_height = height

    if rotation in (90, 270):
        display_width, display_height = (
            display_height, display_width
        )

    pixel_format = stream.get("pix_fmt", "unknown")
    bit_depth = stream.get("bits_per_raw_sample")

    try:
        bit_depth = int(bit_depth)
        if bit_depth <= 0:
            bit_depth = None
    except (ValueError, TypeError):
        bit_depth = None

    if bit_depth is None:
        import re
        match = re.search(
            r"(9|10|12|14|16)(?:le|be)$",
            pixel_format
        )
        if match:
            bit_depth = int(match.group(1))
        elif pixel_format.startswith("p010"):
            bit_depth = 10
        elif pixel_format.startswith("p012"):
            bit_depth = 12
        elif pixel_format in (
            "yuv420p", "yuv422p", "yuv444p",
            "nv12", "nv21", "rgb24", "bgr24"
        ):
            bit_depth = 8

    transfer = stream.get("color_transfer", "unknown")

    if transfer == "smpte2084":
        dynamic_range = "HDR_PQ"
    elif transfer == "arib-std-b67":
        dynamic_range = "HDR_HLG"
    elif transfer in ("unknown", "unspecified"):
        dynamic_range = "unknown"
    else:
        dynamic_range = "SDR"

    return {
        "rotation": rotation,
        "display_width": display_width,
        "display_height": display_height,
        "display_aspect_ratio": str(
            Fraction(display_width, display_height)
        ),
        "display_orientation": (
            "landscape" if display_width > display_height
            else "portrait" if display_height > display_width
            else "square"
        ),
        "sample_aspect_ratio": str(sar),
        "pixel_format": pixel_format,
        "bit_depth": bit_depth,
        "dynamic_range": dynamic_range,
        "color_space": stream.get("color_space", "unknown"),
        "color_transfer": transfer,
        "color_primaries": stream.get("color_primaries", "unknown"),
        "color_range": stream.get("color_range", "unknown"),
        "start_time": stream.get("start_time"),
        "time_base": stream.get("time_base"),
        "requires_rotation": rotation != 0,
        "requires_sar_normalization": sar != 1,
        "requires_hdr_conversion": dynamic_range.startswith("HDR"),
        "high_bit_depth": bit_depth is not None and bit_depth > 8
    }


def inspect_video(video_path):
    path = validate_local_video_path(video_path)

    if not path.is_file():
        raise FileNotFoundError(str(path))

    command = [
        "ffprobe", "-v", "error",
            *secure_input_options(),
        "-select_streams", "v:0",
        "-show_streams", "-show_format",
        "-of", "json", str(path)
    ]

    result = subprocess.run(
        command, capture_output=True,
        text=True, check=True, timeout=30
    )

    data = json.loads(result.stdout)
    stream = data["streams"][0]
    info = data["format"]

    width = int(stream["width"])
    height = int(stream["height"])
    fps = float(Fraction(stream["avg_frame_rate"]))
    duration = float(info["duration"])

    if width <= 0 or height <= 0 or fps <= 0 or duration <= 0:
        raise ValueError("Invalid video metadata")

    return {
        "filename": path.name,
        "path": str(path.resolve()),
        "category": path.parent.name,
        "width": width,
        "height": height,
        "fps": round(fps, 3),
        "duration": round(duration, 3),
        "codec": stream["codec_name"],
        "aspect_ratio": str(Fraction(width, height)),
        "orientation": (
            "landscape" if width > height
            else "portrait" if height > width
            else "square"
        ),
        "size_mb": round(path.stat().st_size / 1024**2, 2),
        "estimated_frames": round(duration * fps),
        **inspect_advanced_metadata(stream),
        "valid": True
    }


def scan_dataset(dataset_path):
    results = []

    for path in sorted(Path(dataset_path).rglob("*")):
        if path.suffix.lower() not in {
            ".mp4", ".mov", ".mkv", ".avi", ".webm"
        }:
            continue

        try:
            results.append(inspect_video(path))
        except Exception as error:
            results.append({
                "filename": path.name,
                "valid": False,
                "error": str(error)
            })

    return results
