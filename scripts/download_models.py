import json
import os
import sys
import time
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

with open(ROOT / "configs/download_models.json", encoding="utf-8") as f:
    config = json.load(f)

DOWNLOAD_CODE = """
import sys
from huggingface_hub import snapshot_download

snapshot_download(
    repo_id=sys.argv[1],
    revision=sys.argv[2],
    local_dir=sys.argv[3],
    ignore_patterns=[
        "*.bin",
        "*.h5",
        "*.msgpack",
        "*.onnx"
    ],
    max_workers=int(sys.argv[4])
)
"""

strategies = [
    ("Standard HTTP", "1", "0", 4),
    ("Standard HTTP - reduced concurrency", "1", "0", 2),
    ("Xet high performance", "0", "1", 4),
    ("Xet standard", "0", "0", 2),
    ("Standard HTTP - single worker", "1", "0", 1),
]

for index, model in enumerate(config["models"], 1):
    target = ROOT / "models" / model["directory"]
    target.mkdir(parents=True, exist_ok=True)

    print(
        f"\n[{index}/{len(config['models'])}] {model['repo_id']}",
        flush=True
    )

    success = False

    for attempt, strategy in enumerate(strategies, 1):
        name, disable_xet, high_performance, workers = strategy

        env = os.environ.copy()
        env["HF_HUB_DISABLE_XET"] = disable_xet
        env["HF_HUB_ENABLE_HF_TRANSFER"] = "0"
        env["HF_XET_HIGH_PERFORMANCE"] = high_performance
        env["HF_HUB_DOWNLOAD_TIMEOUT"] = "120"
        env["HF_HUB_ETAG_TIMEOUT"] = "60"

        print(
            f"Attempt {attempt}/{len(strategies)}: {name}",
            flush=True
        )

        result = subprocess.run(
            [
                sys.executable,
                "-c",
                DOWNLOAD_CODE,
                model["repo_id"],
                model["revision"],
                str(target),
                str(workers)
            ],
            env=env
        )

        if result.returncode == 0:
            success = True
            break

        print(
            "Download interrupted. Preserving downloaded files.",
            flush=True
        )

        time.sleep(5)

    if not success:
        raise RuntimeError(
            f"Could not download {model['repo_id']}. "
            "Run the installer again to resume."
        )

    print(f"Model ready: {target}", flush=True)

print("\nAll AI models are ready.", flush=True)
