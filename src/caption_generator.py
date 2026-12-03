from runtime_paths import PROJECT_ROOT

from src.video_security import validate_local_video_path
from src.video_integrity import validate_video_integrity


def validate_caption_video(video_path):
    path = validate_local_video_path(video_path)

    if path.suffix.lower() != ".mp4":
        raise ValueError("Caption input must be a processed MP4")

    result = validate_video_integrity(path)

    if not result["valid"]:
        raise ValueError("Invalid caption video")

    return path


import os
import time
from pathlib import Path

os.environ["FORCE_QWENVL_VIDEO_READER"] = "decord"

import torch
from transformers import (
    Qwen2_5_VLForConditionalGeneration,
    AutoProcessor
)
from qwen_vl_utils import process_vision_info


class CaptionGenerator:

    def __init__(self, model_path=None, device="cuda:0"):
        import gc
        from src.gpu_profile import detect_gpu, select_profile

        device_index = torch.device(device).index or 0
        detected = detect_gpu(device_index)
        self.device = detected["device"]

        profiles = [detected]

        if model_path is None:
            if detected["profile"] == "high":
                profiles.append({
                    **detected,
                    **select_profile(12, 11, True)
                })

            if detected["profile"] in ("high", "balanced"):
                profiles.append({
                    **detected,
                    **select_profile(6, 5, True)
                })

        self.initial_profile = detected["profile"]
        self.load_errors = []

        for index, profile in enumerate(profiles, 1):
            self.profile = profile

            selected_path = model_path

            if selected_path is None:
                selected_path = (
                    PROJECT_ROOT
                    / "models"
                    / profile["model"]
                )

            try:
                self._load_model(selected_path)
                self.load_attempt_count = index
                self.load_recovered = index > 1
                return

            except torch.cuda.OutOfMemoryError as error:
                self.load_errors.append({
                    "profile": profile["profile"],
                    "model": profile["model"],
                    "message": str(error)
                })

            self.model = None
            self.processor = None

            gc.collect()
            with torch.cuda.device(self.device):
                torch.cuda.empty_cache()

        raise RuntimeError(
            f"Model loading failed: {self.load_errors}"
        )

    def release(self):
        import gc

        self.model = None
        self.processor = None

        gc.collect()

        if torch.cuda.is_available():
            with torch.cuda.device(self.device):
                torch.cuda.empty_cache()

    def _load_model(self, model_path):
        from transformers import BitsAndBytesConfig

        self.model_name = Path(model_path).name

        self.processor = AutoProcessor.from_pretrained(
            str(model_path),
            use_fast=False,
            local_files_only=True
        )

        kwargs = {
            "dtype": torch.bfloat16,
            "device_map": {"": self.device},
            "attn_implementation": "sdpa",
            "local_files_only": True
        }

        if self.profile["quantization"] == "nf4":
            kwargs["quantization_config"] = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_compute_dtype=torch.bfloat16,
                bnb_4bit_use_double_quant=True
            )

        self.model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
            str(model_path), **kwargs
        ).eval()

    def _generate_once(self, video_path, fps=None, max_tokens=None, max_frames=None):
        fps = self.profile["fps"] if fps is None else fps
        max_tokens = self.profile["max_tokens"] if max_tokens is None else max_tokens
        max_frames = self.profile["max_frames"] if max_frames is None else max_frames

        video = validate_caption_video(video_path)

        if not video.is_file():
            raise FileNotFoundError(str(video))

        start = time.perf_counter()

        messages = [{
            "role": "user",
            "content": [
                {
                    "type": "video",
                    "video": (str(video) if __import__('os').name == 'nt' else video.as_uri()),
                    "max_pixels": 360 * 640,
                    "fps": fps,
                    "max_frames": max_frames
                },
                {
                    "type": "text",
                    "text": (
                        "Write an accurate English caption for training "
                        "a video generation model. Describe the main visible "
                        "subjects, their appearance, colors, shapes, textures "
                        "and spatial relationships. Describe actions, motion "
                        "direction, relative speed and temporal changes in "
                        "chronological order. Describe camera framing, angle, "
                        "viewpoint and camera movement when observable. "
                        "Include relevant background, environment, lighting, "
                        "shadows and reflections. Prioritize visually important "
                        "details over minor objects. Do not invent identities, "
                        "locations, brands, vehicle models, exact speeds, "
                        "times, distances or other unsupported information. "
                        "Avoid subjective opinions, emotional interpretations "
                        "and assumptions about intentions. If a detail is "
                        "uncertain, omit it. Distinguish camera movement from "
                        "subject movement. Do not invent scene transitions. "
                        "Use natural, precise, descriptive English. "
                        "Return one coherent paragraph without headings, "
                        "lists, introductory remarks or conclusions."
                    )
                }
            ]
        }]

        text = self.processor.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True
        )

        images, videos, video_kwargs = process_vision_info(
            messages,
            return_video_kwargs=True
        )

        inputs = self.processor(
            text=[text],
            images=images,
            videos=videos,
            padding=True,
            return_tensors="pt",
            **video_kwargs
        ).to(self.device)

        with torch.inference_mode():
            generated = self.model.generate(
                **inputs,
                max_new_tokens=max_tokens,
                do_sample=False
            )

        caption = self.processor.batch_decode(
            generated[:, inputs.input_ids.shape[1]:],
            skip_special_tokens=True
        )[0].strip()

        return {
            "filename": video.name,
            "caption": caption,
            "language": "en",
            "model": self.model_name,
            "gpu_profile": self.profile["profile"],
            "quantization": self.profile["quantization"],
            "processing_seconds": round(
                time.perf_counter() - start, 3
            )
        }


    def generate(self, video_path, fps=None, max_tokens=None, max_frames=None):
        import gc
        from src.caption_validator import validate_caption, normalize_caption

        started = time.perf_counter()

        fps = self.profile["fps"] if fps is None else fps
        tokens = self.profile["max_tokens"] if max_tokens is None else max_tokens
        frames = self.profile["max_frames"] if max_frames is None else max_frames

        attempts = list(dict.fromkeys([
            (frames, tokens),
            (min(frames, 24), min(tokens, 192)),
            (min(frames, 16), min(tokens, 160)),
            (min(frames, 8), min(tokens, 128))
        ]))

        errors = []

        for index, (frame_limit, token_limit) in enumerate(attempts, 1):
            try:
                result = self._generate_once(
                    video_path,
                    fps=fps,
                    max_tokens=token_limit,
                    max_frames=frame_limit
                )

                original_caption = result["caption"]
                result["caption"] = normalize_caption(original_caption)
                result["caption_normalized"] = (
                    original_caption != result["caption"]
                )

                validation = validate_caption(result["caption"])

                if validation["valid"]:
                    result.update({
                        "validation": validation,
                        "attempt_count": index,
                        "recovered": index > 1,
                        "max_frames": frame_limit,
                        "max_tokens": token_limit,
                        "previous_errors": errors,
                        "processing_seconds": round(
                            time.perf_counter() - started, 3
                        )
                    })
                    return result

                errors.append({
                    "attempt": index,
                    "type": "invalid_caption",
                    "reasons": validation["reasons"]
                })

            except torch.cuda.OutOfMemoryError as error:
                errors.append({
                    "attempt": index,
                    "type": "cuda_oom",
                    "message": str(error)
                })

            gc.collect()
            torch.cuda.empty_cache()

        raise RuntimeError(
            f"Caption generation failed after {len(attempts)} attempts: {errors}"
        )


    def _generate_batch_once(
        self, video_paths, fps=None,
        max_tokens=None, max_frames=None
    ):
        fps = self.profile["fps"] if fps is None else fps
        max_tokens = self.profile["max_tokens"] if max_tokens is None else max_tokens
        max_frames = self.profile["max_frames"] if max_frames is None else max_frames

        paths = [validate_caption_video(p) for p in video_paths]

        if not paths:
            return []

        started = time.perf_counter()
        conversations = []

        for video in paths:
            if not video.is_file():
                raise FileNotFoundError(str(video))

            messages = [{
                "role": "user",
                "content": [
                    {
                        "type": "video",
                        "video": (str(video) if __import__('os').name == 'nt' else video.as_uri()),
                        "max_pixels": 360 * 640,
                        "fps": fps,
                        "max_frames": max_frames
                    },
                    {
                        "type": "text",
                        "text": (
                            "Write an accurate English caption for training "
                            "a video generation model. Describe the main visible "
                            "subjects, their appearance, colors, shapes, textures "
                            "and spatial relationships. Describe actions, motion "
                            "direction, relative speed and temporal changes in "
                            "chronological order. Describe camera framing, angle, "
                            "viewpoint and camera movement when observable. "
                            "Include relevant background, environment, lighting, "
                            "shadows and reflections. Prioritize visually important "
                            "details over minor objects. Do not invent identities, "
                            "locations, brands, vehicle models, exact speeds, "
                            "times, distances or other unsupported information. "
                            "Avoid subjective opinions, emotional interpretations "
                            "and assumptions about intentions. If a detail is "
                            "uncertain, omit it. Distinguish camera movement from "
                            "subject movement. Do not invent scene transitions. "
                            "Use natural, precise, descriptive English. "
                            "Return one coherent paragraph without headings, "
                            "lists, introductory remarks or conclusions."
                        )
                    }
                ]
            }]

            conversations.append(messages)

        texts = [
            self.processor.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=True
            )
            for messages in conversations
        ]

        images, videos, video_kwargs = process_vision_info(
            conversations,
            return_video_kwargs=True
        )

        tokenizer = self.processor.tokenizer
        original_padding = tokenizer.padding_side

        try:
            tokenizer.padding_side = "left"

            inputs = self.processor(
                text=texts,
                images=images,
                videos=videos,
                padding=True,
                return_tensors="pt",
                **video_kwargs
            ).to(self.device)

            with torch.inference_mode():
                generated = self.model.generate(
                    **inputs,
                    max_new_tokens=max_tokens,
                    do_sample=False
                )

            captions = self.processor.batch_decode(
                generated[:, inputs.input_ids.shape[1]:],
                skip_special_tokens=True
            )

        finally:
            tokenizer.padding_side = original_padding

        if len(captions) != len(paths):
            raise RuntimeError("Caption batch count mismatch")

        elapsed = time.perf_counter() - started

        return [
            {
                "filename": video.name,
                "caption": caption.strip(),
                "language": "en",
                "model": self.model_name,
                "gpu_profile": self.profile["profile"],
                "quantization": self.profile["quantization"],
                "batch_size": len(paths),
                "batch_processing_seconds": round(elapsed, 3)
            }
            for video, caption in zip(paths, captions)
        ]
