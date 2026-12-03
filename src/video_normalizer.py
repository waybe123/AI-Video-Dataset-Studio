from src.video_security import (
    secure_input_options,
    validate_local_video_path
)
import subprocess
from pathlib import Path
from src.video_inspector import inspect_video
from src.video_integrity import validate_video_integrity
from src.vfr_detector import detect_vfr


def get_normalization_reasons(metadata, is_vfr=False):
    reasons = []

    if metadata["requires_rotation"]:
        reasons.append("rotation")

    if metadata["requires_sar_normalization"]:
        reasons.append("non_square_pixels")

    if metadata["requires_hdr_conversion"]:
        reasons.append("hdr_conversion")

    if metadata["high_bit_depth"]:
        reasons.append("high_bit_depth")

    if metadata["width"] % 2 or metadata["height"] % 2:
        reasons.append("odd_dimensions")

    if metadata["color_range"] == "pc":
        reasons.append("full_color_range")

    start = float(metadata.get("start_time") or 0)

    if abs(start) > 0.001:
        reasons.append("timestamp_offset")

    if is_vfr:
        reasons.append("variable_frame_rate")

    return reasons


def validate_normalized_output(
    output_path, original, width, height,
    is_vfr, target_fps, source_integrity
):
    output = inspect_video(output_path)
    integrity = validate_video_integrity(output_path)

    expected_fps = target_fps if is_vfr else original["fps"]

    expected_duration = original.get(
        "decoded_duration", original["duration"]
    )

    output_timing = detect_vfr(output_path) if is_vfr else None

    actual_duration = (
        output_timing["decoded_duration"]
        if output_timing is not None
        else output["duration"]
    )

    checks = {
        "integrity": integrity["valid"],
        "width": output["width"] == width,
        "height": output["height"] == height,
        "rotation": output["rotation"] == 0,
        "square_pixels": output["sample_aspect_ratio"] == "1",
        "codec": output["codec"] == "h264",
        "pixel_format": output["pixel_format"] == "yuv420p",
        "bit_depth": output["bit_depth"] == 8,
        "hdr_removed": not output["requires_hdr_conversion"],
        "limited_range": output["color_range"] == "tv",
        "timestamp": abs(float(output["start_time"] or 0)) < 0.001,
        "fps": abs(output["fps"] - expected_fps) <= 0.01,
        "duration": abs(
            actual_duration - expected_duration
        ) <= max(0.1, 2 / expected_fps)
    }

    if is_vfr:
        checks["constant_frame_rate"] = not output_timing["is_vfr"]
    else:
        checks["frame_count_preserved"] = (
            integrity["decoded_frames"]
            == source_integrity["decoded_frames"]
        )

    if original["requires_hdr_conversion"]:
        checks["bt709_space"] = output["color_space"] == "bt709"
        checks["bt709_transfer"] = output["color_transfer"] == "bt709"
        checks["bt709_primaries"] = output["color_primaries"] == "bt709"

    failed = [name for name, passed in checks.items() if not passed]

    if failed:
        raise ValueError(
            f"Normalization validation failed: {failed}"
        )

    return {
        "verified": True,
        "checks": checks,
        "decoded_frames": integrity["decoded_frames"],
        "duration": output["duration"],
        "expected_duration": expected_duration,
        "decoded_duration": actual_duration,
        "source_metadata_duration": original["duration"],
        "source_duration_estimated": original.get(
            "duration_estimated", False
        ),
        "duration_difference": round(
            actual_duration - expected_duration, 9
        ),
        "fps": output["fps"]
    }


def normalize_video(
    video_path,
    output_path,
    is_vfr=False,
    target_fps=60,
    use_gpu=True,
    source_timing=None
):
    source = validate_local_video_path(video_path)
    output = Path(output_path)

    if not source.is_file():
        raise FileNotFoundError(str(source))

    if source.resolve() == output.resolve():
        raise ValueError("Source and output must differ")

    if output.exists():
        raise FileExistsError(str(output))

    if target_fps <= 0:
        raise ValueError("Invalid target FPS")

    metadata = inspect_video(source)
    reasons = get_normalization_reasons(metadata, is_vfr)

    if not reasons:
        return {
            "path": str(source.resolve()),
            "normalized": False,
            "reasons": [],
            "encoder": None
        }

    source_integrity = validate_video_integrity(source)

    if not source_integrity["valid"]:
        raise ValueError(
            f"Invalid source video: {source_integrity['errors']}"
        )

    if is_vfr:
        if source_timing is None:
            source_timing = detect_vfr(source)

        metadata["decoded_duration"] = source_timing["decoded_duration"]
        metadata["duration_estimated"] = source_timing["duration_estimated"]
        metadata["duration_method"] = source_timing["duration_method"]

    if metadata["rotation"] not in (0, 90, 180, 270):
        raise ValueError("Unsupported rotation angle")

    width = max(
        2, round(metadata["display_width"] / 2) * 2
    )

    height = max(
        2, round(metadata["display_height"] / 2) * 2
    )

    filters = [
        "settb=AVTB",
        "setpts=PTS-STARTPTS"
    ]

    if metadata["requires_hdr_conversion"]:
        filters.extend([
            "zscale=t=linear:npl=100",
            "format=gbrpf32le",
            "zscale=p=bt709",
            "tonemap=tonemap=mobius:desat=2",
            "zscale=t=bt709:m=bt709:r=limited:dither=error_diffusion"
        ])

    input_range = "auto"

    if metadata["requires_hdr_conversion"]:
        input_range = "tv"
    elif metadata["color_range"] in ("pc", "tv"):
        input_range = metadata["color_range"]

    filters.extend([
        f"scale={width}:{height}:flags=lanczos:in_range={input_range}:out_range=tv",
        "setsar=1",
        "format=yuv420p"
    ])

    if is_vfr:
        filters.append(
            f"fps={target_fps}:start_time=0"
        )

    color_options = ["-color_range", "tv"]

    if metadata["requires_hdr_conversion"]:
        color_options.extend([
            "-colorspace", "bt709",
            "-color_primaries", "bt709",
            "-color_trc", "bt709"
        ])
    else:
        for field, option in [
            ("color_space", "-colorspace"),
            ("color_primaries", "-color_primaries"),
            ("color_transfer", "-color_trc")
        ]:
            value = metadata.get(field)

            if value not in (None, "unknown", "unspecified"):
                color_options.extend([option, value])

    encoders = []

    if use_gpu:
        encoders.append((
            "h264_nvenc",
            ["-preset", "p5", "-rc", "vbr",
             "-cq", "16", "-b:v", "0"]
        ))

    encoders.append((
        "libx264",
        ["-preset", "medium", "-crf", "16"]
    ))

    output.parent.mkdir(parents=True, exist_ok=True)

    errors = []

    for encoder, options in encoders:
        command = [
            "ffmpeg", "-hide_banner", "-loglevel", "error",
            "-nostdin", "-n",
            "-threads", "2",
            "-filter_threads", "2",
            "-autorotate", "1",
            *secure_input_options(),
            "-i", str(source),
            "-map", "0:v:0",
            "-vf", ",".join(filters),
            "-fps_mode", "cfr" if is_vfr else "passthrough",
            "-c:v", encoder,
            *options,
            "-pix_fmt", "yuv420p",
            *color_options,
            "-bsf:v", "h264_metadata=video_full_range_flag=0",
            "-map_metadata", "-1",
            "-map_chapters", "-1",
            "-an",
            "-movflags", "+faststart",
            str(output)
        ]

        try:
            subprocess.run(
                command,
                capture_output=True,
                text=True,
                check=True,
                timeout=1800
            )

            validation = validate_normalized_output(
                output, metadata, width, height,
                is_vfr, target_fps, source_integrity
            )

            return {
                "validation": validation,
                "path": str(output.resolve()),
                "normalized": True,
                "reasons": reasons,
                "encoder": encoder,
                "width": width,
                "height": height,
                "previous_errors": errors
            }

        except (subprocess.SubprocessError, OSError, ValueError) as error:
            output.unlink(missing_ok=True)

            errors.append({
                "encoder": encoder,
                "error": str(error),
                "stderr": str(getattr(error, "stderr", ""))
            })

    raise RuntimeError(f"Video normalization failed: {errors}")
