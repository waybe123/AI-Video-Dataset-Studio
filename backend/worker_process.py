import os
import sys
import signal
import subprocess
from pathlib import Path


from runtime_paths import PROJECT_ROOT


def start_worker(config_path):
    config_path = Path(config_path).resolve()

    if not config_path.is_file():
        raise FileNotFoundError(config_path)

    import psutil

    env = os.environ.copy()
    env["DATASET_PARENT_PID"] = str(os.getpid())
    env["DATASET_PARENT_CREATED_AT"] = str(
        psutil.Process(os.getpid()).create_time()
    )
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    options = {}

    if os.name == "nt":
        options["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        options["start_new_session"] = True

        if (
            "PYTORCH_ALLOC_CONF" not in env
            and "PYTORCH_CUDA_ALLOC_CONF" not in env
        ):
            env["PYTORCH_CUDA_ALLOC_CONF"] = (
                "expandable_segments:True"
            )

    if getattr(sys, "frozen", False):
        command = [
            sys.executable,
            "--worker",
            str(config_path)
        ]
    else:
        command = [
            sys.executable,
            "-u",
            "-m",
            "backend.dataset_worker",
            str(config_path)
        ]

    return subprocess.Popen(
        command,
        cwd=str(PROJECT_ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
        **options
    )


def stop_worker(process, timeout=10):
    if os.name == "nt":
        if process.poll() is None:
            subprocess.run(
                [
                    "taskkill",
                    "/PID", str(process.pid),
                    "/T", "/F"
                ],
                capture_output=True,
                timeout=timeout,
                check=True
            )

        return process.wait(timeout=timeout)

    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass

    try:
        process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        pass

    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass

    return process.wait(timeout=timeout)
