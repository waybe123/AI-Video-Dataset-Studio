from runtime_paths import PROJECT_ROOT
import json
from pathlib import Path


class ModelProfileEngine:

    def __init__(self, config_path=None):
        if config_path is None:
            config_path = (
                PROJECT_ROOT
                / "configs/model_profiles.json"
            )

        self.profiles = json.loads(
            Path(config_path).read_text(encoding="utf-8")
        )

    def list_models(self):
        return [
            {
                "id": key,
                "name": profile["name"],
                "developer": profile["developer"],
                "status": profile["status"],
                "training_verified": profile.get(
                    "training_verified", False
                )
            }
            for key, profile in self.profiles.items()
        ]

    def get_profile(self, model_id):
        if model_id not in self.profiles:
            raise ValueError(f"Unsupported model: {model_id}")

        return self.profiles[model_id]

    def get_processing_settings(self, model_id, orientation):
        profile = self.get_profile(model_id)

        if orientation not in profile["resolutions"]:
            raise ValueError(
                f"Unsupported orientation: {orientation}"
            )

        width, height = profile["resolutions"][orientation]
        fps = profile["fps"]

        return {
            "model_id": model_id,
            "width": width,
            "height": height,
            "fps": fps,
            "frame_buckets": profile["frame_buckets"],
            "duration_buckets": [
                frames / fps
                for frames in profile["frame_buckets"]
            ],
            "codec": profile["codec"],
            "caption_format": profile["caption_format"],
            "caption_layout": profile["caption_layout"],
            "keep_audio": profile["keep_audio"],
            "training_verified": profile.get(
                "training_verified", False
            )
        }
