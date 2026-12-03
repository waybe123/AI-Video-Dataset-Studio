from runtime_paths import PROJECT_ROOT
import cv2
import torch
import numpy as np

from pathlib import Path
from PIL import Image
from torchvision.ops import nms
from transformers import (
    AutoProcessor,
    AutoModelForZeroShotObjectDetection
)


CATEGORY_PROMPTS = {
    "automotive": "car. truck. motorcycle. bus.",
    "aviation": "airplane. helicopter. aircraft.",
    "marine": "ship. boat. yacht. sailboat.",
    "architecture": "building. house. skyscraper. bridge.",
    "nature": "tree. mountain. animal. waterfall. flower. forest."
}


class ObjectDetector:

    def __init__(
        self,
        model_path=None,
        device=None,
        box_threshold=0.25,
        text_threshold=0.25,
        nms_threshold=0.5
    ):
        if model_path is None:
            model_path = (
                PROJECT_ROOT
                / "models"
                / "grounding-dino-tiny"
            )

        self.device = torch.device(
            device or (
                "cuda" if torch.cuda.is_available()
                else "cpu"
            )
        )

        self.box_threshold = box_threshold
        self.text_threshold = text_threshold
        self.nms_threshold = nms_threshold

        for threshold in (
            box_threshold,
            text_threshold,
            nms_threshold
        ):
            if not 0 <= threshold <= 1:
                raise ValueError("Invalid detection threshold")

        self.processor = AutoProcessor.from_pretrained(
            model_path,
            local_files_only=True
        )

        self.model = (
            AutoModelForZeroShotObjectDetection
            .from_pretrained(
                model_path,
                local_files_only=True
            )
            .to(self.device)
            .eval()
        )

    def detect(self, frame, category):

        if category not in CATEGORY_PROMPTS:
            raise ValueError(f"Unsupported category: {category}")

        if (
            not isinstance(frame, np.ndarray)
            or frame.ndim != 3
            or frame.shape[2] != 3
            or frame.size == 0
            or frame.dtype != np.uint8
        ):
            raise ValueError("Invalid BGR image")

        height, width = frame.shape[:2]

        image = Image.fromarray(
            cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        )

        inputs = self.processor(
            images=image,
            text=CATEGORY_PROMPTS[category],
            return_tensors="pt"
        ).to(self.device)

        with torch.inference_mode():
            outputs = self.model(**inputs)

        logits = outputs.logits

        if (
            torch.isnan(logits).any()
            or torch.isposinf(logits).any()
            or not torch.isfinite(logits).any()
            or not torch.isfinite(outputs.pred_boxes).all()
        ):
            raise RuntimeError("Invalid model outputs")

        result = (
            self.processor
            .post_process_grounded_object_detection(
                outputs,
                inputs.input_ids,
                threshold=self.box_threshold,
                text_threshold=self.text_threshold,
                target_sizes=[(height, width)]
            )[0]
        )

        boxes = result["boxes"].detach().float().cpu()
        scores = result["scores"].detach().float().cpu()

        labels = (
            result["text_labels"]
            if "text_labels" in result
            else result["labels"]
        )

        if (
            not torch.isfinite(boxes).all()
            or not torch.isfinite(scores).all()
        ):
            raise RuntimeError("Invalid detection results")

        raw_count = len(boxes)

        boxes[:, 0::2].clamp_(0, width)
        boxes[:, 1::2].clamp_(0, height)

        valid = (
            (boxes[:, 2] > boxes[:, 0])
            & (boxes[:, 3] > boxes[:, 1])
        )

        valid_indices = torch.where(valid)[0]

        boxes = boxes[valid]
        scores = scores[valid]

        keep = nms(
            boxes,
            scores,
            self.nms_threshold
        )

        detections = []

        for index in keep.tolist():
            x1, y1, x2, y2 = boxes[index].tolist()

            original_index = int(valid_indices[index])

            detections.append({
                "label": str(labels[original_index]),
                "confidence": float(scores[index]),
                "box": [x1, y1, x2, y2],
                "normalized_box": [
                    x1 / width,
                    y1 / height,
                    x2 / width,
                    y2 / height
                ],
                "area_ratio": (
                    (x2 - x1) * (y2 - y1)
                    / (width * height)
                )
            })

        return {
            "category": category,
            "width": width,
            "height": height,
            "raw_detections": raw_count,
            "filtered_detections": len(detections),
            "detections": detections,
            "device": str(self.device),
            "precision": "fp32"
        }


    def detect_batch(self, frames, category):

        if category not in CATEGORY_PROMPTS:
            raise ValueError(f"Unsupported category: {category}")

        if not frames:
            return []

        images = []
        sizes = []

        for frame in frames:
            if (
                not isinstance(frame, np.ndarray)
                or frame.ndim != 3
                or frame.shape[2] != 3
                or frame.size == 0
                or frame.dtype != np.uint8
            ):
                raise ValueError("Invalid BGR image")

            height, width = frame.shape[:2]

            sizes.append((height, width))

            images.append(
                Image.fromarray(
                    cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                )
            )

        inputs = self.processor(
            images=images,
            text=[CATEGORY_PROMPTS[category]] * len(images),
            padding=True,
            return_tensors="pt"
        ).to(self.device)

        with torch.inference_mode():
            outputs = self.model(**inputs)

        logits = outputs.logits

        if (
            torch.isnan(logits).any()
            or torch.isposinf(logits).any()
            or not torch.isfinite(logits).flatten(1).any(dim=1).all()
            or not torch.isfinite(outputs.pred_boxes).all()
        ):
            raise RuntimeError("Invalid batch model outputs")

        results = (
            self.processor
            .post_process_grounded_object_detection(
                outputs,
                inputs.input_ids,
                threshold=self.box_threshold,
                text_threshold=self.text_threshold,
                target_sizes=sizes
            )
        )

        if len(results) != len(frames):
            raise RuntimeError("Batch result count mismatch")

        return [
            self._process_batch_result(
                result, category, height, width
            )
            for result, (height, width) in zip(results, sizes)
        ]

    def _process_batch_result(
        self, result, category, height, width
    ):
        boxes = result["boxes"].detach().float().cpu()
        scores = result["scores"].detach().float().cpu()

        labels = (
            result["text_labels"]
            if "text_labels" in result
            else result["labels"]
        )

        if (
            not torch.isfinite(boxes).all()
            or not torch.isfinite(scores).all()
        ):
            raise RuntimeError("Invalid detection results")

        raw_count = len(boxes)

        boxes[:, 0::2].clamp_(0, width)
        boxes[:, 1::2].clamp_(0, height)

        valid = (
            (boxes[:, 2] > boxes[:, 0])
            & (boxes[:, 3] > boxes[:, 1])
        )

        valid_indices = torch.where(valid)[0]

        boxes = boxes[valid]
        scores = scores[valid]

        keep = nms(
            boxes,
            scores,
            self.nms_threshold
        )

        detections = []

        for index in keep.tolist():
            x1, y1, x2, y2 = boxes[index].tolist()

            original_index = int(valid_indices[index])

            detections.append({
                "label": str(labels[original_index]),
                "confidence": float(scores[index]),
                "box": [x1, y1, x2, y2],
                "normalized_box": [
                    x1 / width,
                    y1 / height,
                    x2 / width,
                    y2 / height
                ],
                "area_ratio": (
                    (x2 - x1) * (y2 - y1)
                    / (width * height)
                )
            })

        return {
            "category": category,
            "width": width,
            "height": height,
            "raw_detections": raw_count,
            "filtered_detections": len(detections),
            "detections": detections,
            "device": str(self.device),
            "precision": "fp32"
        }
