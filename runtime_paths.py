import os
import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    PROJECT_ROOT = Path(sys.executable).resolve().parent
else:
    PROJECT_ROOT = Path(__file__).resolve().parent


def validate_installation_path():
    if os.name != "nt":
        return

    if not str(PROJECT_ROOT).isascii():
        raise RuntimeError(
            "Installation path contains non-ASCII characters. "
            "Move the application to C:\\AI-Video-Dataset-Studio."
        )

    if any("onedrive" in part.lower() for part in PROJECT_ROOT.parts):
        raise RuntimeError(
            "OneDrive installation is not supported. "
            "Move the application to C:\\AI-Video-Dataset-Studio."
        )

    if len(str(PROJECT_ROOT)) > 80:
        raise RuntimeError(
            "Installation path is too long. "
            "Use C:\\AI-Video-Dataset-Studio."
        )


def configure_windows_environment():
    if os.name != "nt":
        return

    validate_installation_path()

    temp_dir = PROJECT_ROOT / "runtime" / "temp"
    cache_dir = PROJECT_ROOT / "runtime" / "cache"

    temp_dir.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)

    os.environ["TEMP"] = str(temp_dir)
    os.environ["TMP"] = str(temp_dir)
    os.environ["HF_HOME"] = str(cache_dir / "huggingface")
    os.environ["HF_HUB_CACHE"] = str(cache_dir / "huggingface" / "hub")
    os.environ["TORCH_HOME"] = str(cache_dir / "torch")

    import tempfile
    tempfile.tempdir = str(temp_dir)


def prepare_safe_video_path(video_path, work_dir):
    source = Path(video_path).resolve()

    if os.name != "nt":
        return source

    if str(source).isascii() and len(str(source)) <= 200:
        return source

    import shutil
    import uuid

    work_dir = Path(work_dir).resolve()

    if not str(work_dir).isascii():
        raise RuntimeError("Unsafe working directory")

    destination = work_dir / (
        "source_" + uuid.uuid4().hex + source.suffix.lower()
    )

    required = source.stat().st_size + 10 * 1024**3

    if shutil.disk_usage(work_dir).free < required:
        raise RuntimeError("Insufficient disk space for safe video copy")

    try:
        shutil.copyfile(source, destination)
    except BaseException:
        destination.unlink(missing_ok=True)
        raise

    return destination


def validate_model_files():
    import json

    models = {
        "grounding-dino-tiny": {
            "model.safetensors": 689359096
        },
        "Qwen2.5-VL-3B-Instruct": {
            "model-00001-of-00002.safetensors": 3982649232,
            "model-00002-of-00002.safetensors": 3526688744
        },
        "Qwen2.5-VL-7B-Instruct": {
            "model-00001-of-00005.safetensors": 3900233256,
            "model-00002-of-00005.safetensors": 3864726320,
            "model-00003-of-00005.safetensors": 3864726424,
            "model-00004-of-00005.safetensors": 3864733680,
            "model-00005-of-00005.safetensors": 1089994880
        }
    }

    errors = []

    for name, weights in models.items():
        folder = PROJECT_ROOT / "models" / name

        required = [
            "config.json",
            "preprocessor_config.json",
            "tokenizer.json",
            "tokenizer_config.json"
        ]

        if name.startswith("Qwen"):
            required += [
                "model.safetensors.index.json",
                "chat_template.json",
                "merges.txt",
                "vocab.json"
            ]
        else:
            required.append("vocab.txt")

        for filename in required:
            path = folder / filename

            if not path.is_file() or path.stat().st_size == 0:
                errors.append(f"Missing or empty: {name}/{filename}")
                continue

            if path.suffix == ".json":
                try:
                    json.loads(path.read_text(encoding="utf-8"))
                except (ValueError, OSError):
                    errors.append(f"Invalid JSON: {name}/{filename}")

        for filename, expected_size in weights.items():
            path = folder / filename

            if not path.is_file():
                errors.append(f"Missing model weight: {name}/{filename}")
            elif path.stat().st_size != expected_size:
                errors.append(f"Incorrect file size: {name}/{filename}")

    if errors:
        raise RuntimeError(
            "Model validation failed:\n" + "\n".join(errors)
        )

    return True


def configure_windows_ffmpeg():
    if os.name != "nt":
        return

    import subprocess

    bin_dir = PROJECT_ROOT / "bin"

    for name in ["ffmpeg.exe", "ffprobe.exe"]:
        executable = bin_dir / name

        if not executable.is_file():
            raise RuntimeError(f"Missing executable: {name}")

        subprocess.run(
            [str(executable), "-version"],
            capture_output=True,
            check=True,
            timeout=15,
            creationflags=subprocess.CREATE_NO_WINDOW
        )

    os.environ["PATH"] = (
        str(bin_dir) + os.pathsep + os.environ.get("PATH", "")
    )


def validate_windows_storage():
    if os.name != "nt":
        return

    import shutil
    import tempfile

    free = shutil.disk_usage(PROJECT_ROOT).free

    if free < 10 * 1024**3:
        raise RuntimeError(
            "Insufficient disk space. At least 10 GiB must be free."
        )

    for name in ["runtime", "outputs", "uploads", "jobs", "datasets"]:
        folder = PROJECT_ROOT / name

        try:
            folder.mkdir(parents=True, exist_ok=True)

            with tempfile.TemporaryFile(dir=folder) as f:
                f.write(b"write-test")
                f.flush()

        except OSError as error:
            raise RuntimeError(
                f"Directory is not writable: {folder}"
            ) from error

    return True


def validate_windows_storage():
    if os.name != "nt":
        return

    import shutil
    import tempfile

    free = shutil.disk_usage(PROJECT_ROOT).free

    if free < 10 * 1024**3:
        raise RuntimeError(
            "Insufficient disk space. At least 10 GiB must be free."
        )

    for name in ["runtime", "outputs", "uploads", "jobs", "datasets"]:
        folder = PROJECT_ROOT / name

        try:
            folder.mkdir(parents=True, exist_ok=True)

            with tempfile.TemporaryFile(dir=folder) as f:
                f.write(b"write-test")
                f.flush()

        except OSError as error:
            raise RuntimeError(
                f"Directory is not writable: {folder}"
            ) from error

    return True


def validate_windows_startup():
    if os.name != "nt":
        return

    validate_installation_path()
    validate_windows_storage()
    configure_windows_environment()
    validate_model_files()
    configure_windows_ffmpeg()

    return True


def find_available_port(preferred=7860):
    import socket

    for port in range(preferred, preferred + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue

    raise RuntimeError("No available local application port")


def show_startup_error(message):
    if os.name == "nt":
        import ctypes

        ctypes.windll.user32.MessageBoxW(
            None,
            str(message),
            "AI Video Dataset Studio - Startup Error",
            0x10
        )
    else:
        print(str(message), file=sys.stderr)
