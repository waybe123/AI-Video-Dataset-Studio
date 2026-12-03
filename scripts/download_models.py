import json
from pathlib import Path
from huggingface_hub import snapshot_download

ROOT = Path(__file__).resolve().parents[1]

with open(ROOT / "configs/download_models.json", encoding="utf-8") as f:
    config = json.load(f)

for index, model in enumerate(config["models"], 1):
    target = ROOT / "models" / model["directory"]

    print(f"\n[{index}/{len(config['models'])}] {model['repo_id']}", flush=True)

    snapshot_download(
        repo_id=model["repo_id"],
        revision=model["revision"],
        local_dir=str(target),
        ignore_patterns=[
            "*.bin",
            "*.h5",
            "*.msgpack",
            "*.onnx"
        ],
        max_workers=4
    )

    print(f"Model ready: {target}", flush=True)

print("\nAll AI models are ready.", flush=True)
