from src.video_security import (
    secure_input_options,
    validate_local_video_path
)
import subprocess
from pathlib import Path


def normalize_to_cfr(video_path, output_path, fps=60, use_gpu=True):
    source = validate_local_video_path(video_path)
    output = Path(output_path)

    if not source.is_file():
        raise FileNotFoundError(str(source))

    if source.resolve() == output.resolve():
        raise ValueError("Source and output must differ")

    if output.exists():
        raise FileExistsError(str(output))

    if fps <= 0:
        raise ValueError("Invalid target FPS")

    output.parent.mkdir(parents=True, exist_ok=True)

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

    errors = []

    for encoder, options in encoders:
        command = [
            "ffmpeg", "-hide_banner", "-loglevel", "error",
            "-nostdin", "-n",
            *secure_input_options(),
            "-i", str(source),
            "-map", "0:v:0",
            "-vf", f"setpts=PTS-STARTPTS,fps={fps}:start_time=0",
            "-fps_mode", "cfr",
            "-c:v", encoder,
            *options,
            "-pix_fmt", "yuv420p",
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

            print(f"CFR normalization successful: {encoder}", flush=True)
            return str(output.resolve())

        except (subprocess.SubprocessError, OSError) as error:
            output.unlink(missing_ok=True)

            errors.append({
                "encoder": encoder,
                "error": str(error),
                "stderr": str(getattr(error, "stderr", ""))
            })

            print(f"CFR encoder failed: {encoder}", flush=True)

    raise RuntimeError(f"CFR normalization failed: {errors}")
