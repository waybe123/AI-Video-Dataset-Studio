import json
import shutil
from pathlib import Path

import tomli_w

from src.model_profile_engine import ModelProfileEngine


class DatasetExporter:
    def __init__(self, model_id, output_dir):
        self.model_id = model_id
        self.profile = ModelProfileEngine().get_profile(model_id)
        self.output_dir = Path(output_dir).resolve()
        self.video_dir = self.output_dir / "videos"
        self.video_dir.mkdir(parents=True, exist_ok=True)
        self.records = []

    def add_clip(self, video_path, caption, metadata):
        source = Path(video_path).resolve()

        if not source.is_file():
            raise FileNotFoundError(str(source))

        if source.suffix.lower() != ".mp4":
            raise ValueError("Expected MP4 video")

        caption = " ".join(caption.split())

        if not caption:
            raise ValueError("Empty caption")

        if metadata.get("verified") is not True:
            raise ValueError("Video is not verified")

        if metadata.get("model_id") != self.model_id:
            raise ValueError("Model profile mismatch")

        clip_id = f"clip_{len(self.records) + 1:06d}"
        video = self.video_dir / f"{clip_id}.mp4"
        text = self.video_dir / f"{clip_id}.txt"

        if video.exists() or text.exists():
            raise FileExistsError(clip_id)

        try:
            shutil.copy2(source, video)
            text.write_text(caption, encoding="utf-8")
        except Exception:
            video.unlink(missing_ok=True)
            text.unlink(missing_ok=True)
            raise

        record = {
            "clip_id": clip_id,
            "video": video.relative_to(self.output_dir).as_posix(),
            "caption_file": text.relative_to(self.output_dir).as_posix(),
            "caption": caption,
            "metadata": metadata
        }

        self.records.append(record)
        return record

    def finalize(self):
        if not self.records:
            raise ValueError("Dataset is empty")

        buckets = sorted({
            (
                r["metadata"]["width"],
                r["metadata"]["height"],
                r["metadata"]["frames"]
            )
            for r in self.records
        })

        trainer = self.profile["trainer"]

        if trainer == "diffusion-pipe":
            config = {
                "size_buckets": [list(b) for b in buckets],
                "directory": [{
                    "path": "./videos",
                    "num_repeats": 1
                }]
            }

            with open(self.output_dir / "dataset.toml", "wb") as f:
                tomli_w.dump(config, f)

        elif trainer == "finetrainers":
            config = {
                "datasets": [{
                    "data_root": "./videos",
                    "dataset_type": "video",
                    "video_resolution_buckets": [
                        [frames, height, width]
                        for width, height, frames in buckets
                    ],
                    "reshape_mode": "bicubic",
                    "remove_common_llm_caption_prefixes": True
                }]
            }

            (self.output_dir / "training.json").write_text(
                json.dumps(config, indent=2),
                encoding="utf-8"
            )

        elif trainer == "finetrainers-legacy":
            instructions = (
                "Mochi 1 embedding preparation\n\n"
                "Run the legacy Mochi embed.py script with:\n"
                'python embed.py "./videos" '
                f'--shape={self.profile["embedding_shape"]}\n'
            )

            (self.output_dir / "EMBEDDING_REQUIRED.txt").write_text(
                instructions, encoding="utf-8"
            )

        manifest = {
            "model_id": self.model_id,
            "model_name": self.profile["name"],
            "trainer": trainer,
            "training_verified": False,
            "total_clips": len(self.records),
            "profile": self.profile,
            "clips": self.records
        }

        (self.output_dir / "manifest.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )

        return {
            "model": self.profile["name"],
            "total_clips": len(self.records),
            "output_dir": str(self.output_dir)
        }

    def create_zip(self):
        manifest = self.output_dir / "manifest.json"

        if not manifest.is_file():
            raise ValueError("Finalize dataset before packaging")

        archive = self.output_dir.with_suffix(".zip")

        if archive.exists():
            raise FileExistsError(str(archive))

        archive_path = shutil.make_archive(
            str(archive.with_suffix("")),
            "zip",
            root_dir=str(self.output_dir)
        )

        return {
            "archive": archive_path,
            "size_mb": round(
                Path(archive_path).stat().st_size / 1024**2, 2
            ),
            "total_clips": len(self.records)
        }
