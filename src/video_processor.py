from src.video_security import (
    secure_input_options,
    validate_local_video_path
)
import os
import subprocess
from pathlib import Path


def process_clip(
    video_path,
    output_path,
    start_time,
    duration,
    width=1280,
    height=720,
    fps=24,
    use_gpu=True,
    target_frames=None,
    accurate_timing=False,
    smart_crop=None
):
    source = validate_local_video_path(video_path)
    output = Path(output_path)

    if not source.is_file():
        raise FileNotFoundError(str(source))

    if source.resolve() == output.resolve():
        raise ValueError("Input and output must differ")

    if duration <= 0 or start_time < 0:
        raise ValueError("Invalid clip timing")

    if min(width, height, fps) <= 0 or width % 2 or height % 2:
        raise ValueError("Invalid output dimensions or FPS")

    output.parent.mkdir(parents=True, exist_ok=True)

    video_filter = (
        f"scale={width}:{height}:"
        "force_original_aspect_ratio=increase,"
        f"crop={width}:{height},"
        f"fps={fps}:start_time=0:round=near:eof_action=pass,setsar=1"
    )

    if smart_crop is not None:
        x = smart_crop["x"]
        y = smart_crop["y"]
        cw = smart_crop["width"]
        ch = smart_crop["height"]
        sw = smart_crop["source_width"]
        sh = smart_crop["source_height"]

        if any(
            type(v) is not int
            for v in (x, y, cw, ch, sw, sh)
        ):
            raise ValueError("Invalid smart crop coordinates")

        if (
            min(x, y) < 0
            or min(cw, ch, sw, sh) < 2
            or x + cw > sw
            or y + ch > sh
            or any(v % 2 for v in (x, y, cw, ch))
        ):
            raise ValueError("Invalid smart crop bounds")

        if abs((cw / ch) / (width / height) - 1) >= 0.005:
            raise ValueError("Smart crop aspect ratio mismatch")

        from src.video_inspector import inspect_video

        info = inspect_video(source)

        if info["width"] != sw or info["height"] != sh:
            raise ValueError("Smart crop source dimensions mismatch")

        video_filter = (
            f"crop={cw}:{ch}:{x}:{y},"
            f"scale={width}:{height}:"
            "force_original_aspect_ratio=increase,"
            f"crop={width}:{height},"
            f"fps={fps}:start_time=0:round=near:eof_action=pass,"
            "setsar=1"
        )

    if accurate_timing:
        video_filter = (
            f"settb=AVTB,trim=start={start_time}:end={start_time + duration},"
            "setpts=PTS-STARTPTS,"
            + video_filter
        )
    elif target_frames is not None:
        video_filter = (
            f"settb=AVTB,trim=duration={duration},"
            "setpts=PTS-STARTPTS,"
            + video_filter
        )

    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "error",
        "-nostdin", "-y",
        *([] if accurate_timing else ["-ss", str(start_time)]),
        *(
            [
                "-threads",
                os.environ["VIDEO_PROCESSOR_THREADS"],
                "-filter_threads",
                os.environ["VIDEO_PROCESSOR_THREADS"]
            ]
            if os.environ.get("VIDEO_PROCESSOR_THREADS")
            else []
        ),
        *secure_input_options(),
            "-i", str(source),
        "-map", "0:v:0",
        "-vf", video_filter
    ]

    if target_frames is not None:
        command += ["-frames:v", str(target_frames)]
    else:
        command += ["-t", str(duration)]

    if use_gpu:
        command += [
            "-c:v", "h264_nvenc",
            "-preset", "p5",
            "-rc", "vbr",
            "-cq", "18",
            "-b:v", "0"
        ]
    else:
        command += [
            "-c:v", "libx264",
            "-preset", "medium",
            "-crf", "18"
        ]

    command += [
        "-pix_fmt", "yuv420p",
        "-map_metadata", "-1",
        "-map_chapters", "-1",
        "-an",
        "-movflags", "+faststart",
        str(output)
    ]

    subprocess.run(
        command, check=True,
        capture_output=True, text=True,
        timeout=600
    )

    return str(output.resolve())


def _process_model_clip_once(video_path, output_path, clip, use_gpu=True, accurate_timing=False):
    import json
    from fractions import Fraction

    output = Path(output_path)

    if Path(video_path).resolve() == output.resolve():
        raise ValueError("Input and output must differ")

    if output.exists():
        raise FileExistsError(str(output))

    try:
        process_clip(
            video_path=video_path,
            output_path=output,
            start_time=clip["start_time"],
            duration=clip["duration"],
            width=clip["target_width"],
            height=clip["target_height"],
            fps=clip["target_fps"],
            use_gpu=use_gpu,
            target_frames=clip["target_frames"],
            accurate_timing=accurate_timing,
            smart_crop=clip.get("smart_crop")
        )

        result = subprocess.run(
            [
                "ffprobe", "-v", "error",
            *secure_input_options(),
                "-select_streams", "v:0",
                "-count_frames",
                "-show_streams",
                "-of", "json",
                str(output)
            ],
            capture_output=True,
            text=True,
            check=True,
            timeout=120
        )

        if result.stderr.strip():
            raise ValueError(
                "Output decoder errors: " + result.stderr[:2000]
            )

        stream = json.loads(result.stdout)["streams"][0]

        actual_frames = int(stream["nb_read_frames"])
        actual_fps = float(Fraction(stream["avg_frame_rate"]))

        if actual_frames != clip["target_frames"]:
            raise ValueError(
                f"Frame mismatch: {actual_frames} != "
                f"{clip['target_frames']}"
            )

        if abs(actual_fps - clip["target_fps"]) > 0.001:
            raise ValueError("FPS mismatch")

        if (
            stream["width"] != clip["target_width"]
            or stream["height"] != clip["target_height"]
        ):
            raise ValueError("Resolution mismatch")

        if stream["codec_name"] != "h264":
            raise ValueError("Codec mismatch")

        return {
            "path": str(output.resolve()),
            "model_id": clip["model_id"],
            "frames": actual_frames,
            "fps": actual_fps,
            "width": stream["width"],
            "height": stream["height"],
            "codec": stream["codec_name"],
            "verified": True,
            "smart_crop_applied": clip.get("smart_crop") is not None,
            "smart_crop": clip.get("smart_crop")
        }

    except Exception:
        output.unlink(missing_ok=True)
        raise


def process_model_clip(video_path, output_path, clip, use_gpu=True):
    output = Path(output_path)

    if Path(video_path).resolve() == output.resolve():
        raise ValueError("Input and output must differ")

    if output.exists():
        raise FileExistsError(str(output))

    attempts = []
    methods = (
        [(True, False), (True, True),
         (False, False), (False, True)]
        if use_gpu else [(False, False), (False, True)]
    )

    for gpu, accurate in methods:
        encoder = "h264_nvenc" if gpu else "libx264"

        try:
            result = _process_model_clip_once(
                video_path, output_path, clip,
                use_gpu=gpu, accurate_timing=accurate
            )

            result["encoder"] = encoder
            result["accurate_timing"] = accurate
            result["recovered"] = bool(attempts)
            result["attempt_count"] = len(attempts) + 1
            result["previous_errors"] = attempts

            return result

        except (subprocess.SubprocessError, ValueError) as error:
            attempts.append({
                "encoder": encoder,
                "accurate_timing": accurate,
                "error": str(error),
                "stderr": getattr(error, "stderr", None)
            })

            print(
                f"Encoding attempt failed: {encoder}: {error}",
                flush=True
            )

    raise RuntimeError(f"All encoding attempts failed: {attempts}")
