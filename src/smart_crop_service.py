from src.video_inspector import inspect_video
from src.smart_crop_runtime import SmartCropRuntime
from src.smart_crop_sampler import sample_clip
from src.smart_crop_planner import plan_static_crop


class SmartCropService:
    def __init__(self, use_gpu=True):
        self.runtime = SmartCropRuntime(use_gpu=use_gpu)

    def plan(self, video_path, clip, category):
        info = inspect_video(video_path)

        sw = info["width"]
        sh = info["height"]
        tw = clip["target_width"]
        th = clip["target_height"]

        ratio_difference = abs(
            (sw / sh) / (tw / th) - 1
        )

        if ratio_difference < 0.005:
            return {
                "enabled": False,
                "reason": "matching_aspect_ratio",
                "crop": None,
                "requires_review": False
            }

        attempts = []

        for force_cpu in (False, True):
            detector = None

            try:
                detector = self.runtime.get_detector(
                    force_cpu=force_cpu
                )

                device = self.runtime.device

                sampling = sample_clip(
                    video_path=video_path,
                    start_time=clip["start_time"],
                    duration=clip["duration"],
                    detector=detector,
                    category=category,
                    sample_fps=2 if device == "cuda" else 1,
                    max_samples=16 if device == "cuda" else 5
                )

                if sampling["successful_samples"] == 0:
                    raise RuntimeError("No successful samples")

                if sampling["sampling_coverage"] < 0.8:
                    raise RuntimeError("Insufficient sampling coverage")

                crop = plan_static_crop(
                    sampling["width"],
                    sampling["height"],
                    tw,
                    th,
                    sampling["samples"]
                )

                requires_review = (
                    crop["requires_review"]
                    or sampling["sampling_coverage"] < 1
                )

                return {
                    "enabled": True,
                    "reason": crop["strategy"],
                    "crop": crop,
                    "device": device,
                    "requested_samples": sampling[
                        "requested_samples"
                    ],
                    "successful_samples": sampling[
                        "successful_samples"
                    ],
                    "sampling_coverage": sampling[
                        "sampling_coverage"
                    ],
                    "sampling_errors": sampling["errors"],
                    "requires_review": requires_review,
                    "recovered": bool(attempts),
                    "previous_errors": attempts
                }

            except Exception as error:
                attempts.append({
                    "device": self.runtime.device,
                    "error": str(error)
                })

                failed_device = self.runtime.device

                detector = None
                self.runtime.release()

                if failed_device == "cpu" or force_cpu:
                    break

            finally:
                detector = None

        return {
            "enabled": False,
            "reason": "analysis_failed_center_fallback",
            "crop": None,
            "requires_review": True,
            "previous_errors": attempts
        }

    def before_caption(self):
        self.runtime.before_caption()

    def release(self):
        self.runtime.release()
