import os
import signal
import subprocess
import threading
import time

import psutil


def parent_is_alive(parent_pid, parent_created_at):
    try:
        parent = psutil.Process(parent_pid)

        return (
            parent.is_running()
            and parent.status() != psutil.STATUS_ZOMBIE
            and abs(
                parent.create_time() - parent_created_at
            ) < 0.01
        )

    except psutil.NoSuchProcess:
        return False


def terminate_worker_tree():
    if os.name == "nt":
        try:
            subprocess.run(
                [
                    "taskkill",
                    "/PID", str(os.getpid()),
                    "/T", "/F"
                ],
                capture_output=True,
                timeout=10
            )
        finally:
            os._exit(1)

    else:
        os.killpg(os.getpgrp(), signal.SIGKILL)


def start_parent_watchdog(
    parent_pid,
    parent_created_at,
    interval=1.0
):
    if os.name != "nt" and os.getpgrp() != os.getpid():
        raise RuntimeError(
            "Worker must run in an isolated process group"
        )

    def monitor():
        while True:
            if not parent_is_alive(
                parent_pid,
                parent_created_at
            ):
                terminate_worker_tree()
                return

            time.sleep(interval)

    thread = threading.Thread(
        target=monitor,
        name="parent-process-watchdog",
        daemon=True
    )

    thread.start()

    return thread
