import os
import math
import platform
from pathlib import Path

import psutil
import torch


GIB = 1024 ** 3


def detect_cpu():
    logical = psutil.cpu_count(logical=True) or 1
    physical = psutil.cpu_count(logical=False) or logical

    try:
        affinity = len(psutil.Process().cpu_affinity())
    except (AttributeError, OSError, psutil.Error):
        affinity = logical

    quota = None

    try:
        raw = Path("/sys/fs/cgroup/cpu.max").read_text().split()

        if raw[0] != "max":
            quota = int(raw[0]) / int(raw[1])

    except (OSError, ValueError, IndexError, ZeroDivisionError):
        pass

    effective = float(min(logical, affinity))

    if quota is not None:
        effective = min(effective, quota)

    return {
        "logical_cpus": logical,
        "physical_cpus": physical,
        "affinity_cpus": affinity,
        "quota_cpus": quota,
        "effective_cpus": round(effective, 3)
    }


def detect_memory():
    memory = psutil.virtual_memory()

    total = memory.total
    available = memory.available
    source = "system"

    root = Path("/sys/fs/cgroup")

    try:
        limit = (root / "memory.max").read_text().strip()

        if limit != "max":
            limit = int(limit)
            current = int(
                (root / "memory.current").read_text()
            )

            stats = dict(
                line.split()
                for line in
                (root / "memory.stat").read_text().splitlines()
            )

            cache = int(stats.get("inactive_file", 0))

            total = min(total, limit)
            available = min(
                available,
                max(0, limit - current + cache),
                total
            )

            source = "cgroup_v2"

    except (OSError, ValueError):
        pass

    return {
        "total_gib": round(total / GIB, 3),
        "available_gib": round(available / GIB, 3),
        "source": source
    }


def detect_gpu():
    if not torch.cuda.is_available():
        return {
            "available": False,
            "name": None,
            "total_gib": 0,
            "free_gib": 0
        }

    free, total = torch.cuda.mem_get_info()

    return {
        "available": True,
        "name": torch.cuda.get_device_name(
            torch.cuda.current_device()
        ),
        "total_gib": round(total / GIB, 3),
        "free_gib": round(free / GIB, 3)
    }


def recommend_workers(cpu, memory, gpu):
    effective = cpu["effective_cpus"]
    available = memory["available_gib"]

    cpu_limit = max(1, math.floor(effective / 2))
    ram_limit = max(1, math.floor((available - 4) / 2))

    workers = max(1, min(cpu_limit, ram_limit, 4))

    if available < 8:
        workers = 1

    encoding_workers = 1

    if gpu["available"] and gpu["free_gib"] >= 10:
        encoding_workers = min(workers, 3)

    quality_workers = min(workers, 2)

    return {
        "cpu_workers": workers,
        "encoding_workers": encoding_workers,
        "quality_workers": quality_workers,
        "ffmpeg_threads": max(
            1, min(4, math.floor(effective / encoding_workers))
        ),
        "opencv_threads": 1,
        "torch_cpu_threads": max(
            1, min(6, math.floor(effective))
        ),
        "caption_workers": 1,
        "object_detection_workers": 1,
        "max_pending_encoding": encoding_workers * 2,
        "max_pending_quality": quality_workers * 2,
        "clip_batch_size": min(
            8, max(1, encoding_workers * 2)
        )
    }


def detect_hardware():
    cpu = detect_cpu()
    memory = detect_memory()
    gpu = detect_gpu()

    return {
        "platform": platform.system(),
        "cpu": cpu,
        "memory": memory,
        "gpu": gpu,
        "recommended": recommend_workers(cpu, memory, gpu)
    }
