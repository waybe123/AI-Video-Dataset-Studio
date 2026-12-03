import gc
import torch


def select_detection_device(
    total_gib,
    free_gib,
    cuda_available=True
):
    if not cuda_available:
        return "cpu"

    if total_gib < 11.5:
        return "cpu"

    if free_gib < 4.0:
        return "cpu"

    return "cuda"


class SmartCropRuntime:
    def __init__(self, use_gpu=True):
        self.use_gpu = use_gpu
        self.detector = None
        self.device = None
        self.load_count = 0

    def choose_device(self):
        if not self.use_gpu or not torch.cuda.is_available():
            return "cpu"

        free, total = torch.cuda.mem_get_info()

        return select_detection_device(
            total / 1024**3,
            free / 1024**3
        )

    def release(self):
        if self.detector is not None:
            self.detector = None
            self.device = None

            gc.collect()

            if torch.cuda.is_available():
                torch.cuda.empty_cache()

    def get_detector(self, force_cpu=False):
        from src.object_detector import ObjectDetector

        device = (
            "cpu" if force_cpu
            else self.choose_device()
        )

        if (
            self.detector is not None
            and self.device == device
        ):
            return self.detector

        self.release()

        try:
            self.detector = ObjectDetector(device=device)
            self.device = device
            self.load_count += 1

        except torch.cuda.OutOfMemoryError:
            self.release()

            if device != "cuda":
                raise

            self.detector = ObjectDetector(device="cpu")
            self.device = "cpu"
            self.load_count += 1

        return self.detector

    def before_caption(self):
        if self.device == "cuda":
            self.release()

    def status(self):
        return {
            "loaded": self.detector is not None,
            "device": self.device,
            "load_count": self.load_count
        }
