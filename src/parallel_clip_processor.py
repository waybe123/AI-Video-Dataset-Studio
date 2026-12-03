from pathlib import Path
from src.performance_profiler import PerformanceProfiler

from src.parallel_executor import ParallelExecutor
from src.video_processor import process_model_clip
from src.quality_analyzer_v2 import analyze_quality_v2


class ParallelClipProcessor:

    def __init__(self, settings, use_gpu=True):
        self.settings = dict(settings)
        self.use_gpu = use_gpu
        self.profiler = PerformanceProfiler()

        self.encoding_executor = ParallelExecutor(
            workers=settings["encoding_workers"],
            max_pending=settings["max_pending_encoding"]
        )

        self.quality_executor = ParallelExecutor(
            workers=settings["quality_workers"],
            max_pending=settings["max_pending_quality"]
        )

    def encode(self, task):
        output = Path(task["output"])

        metadata = process_model_clip(
            task["source"],
            output,
            dict(task["clip"]),
            use_gpu=self.use_gpu
        )

        return {
            "task": task,
            "path": output,
            "metadata": metadata
        }

    @staticmethod
    def analyze(encoded):
        quality = analyze_quality_v2(encoded["path"])

        metadata = dict(encoded["metadata"])
        metadata["quality"] = quality

        return {
            "task": encoded["task"],
            "path": encoded["path"],
            "metadata": metadata,
            "quality": quality
        }

    def process_batch(self, tasks):
        tasks = list(tasks)

        if len(tasks) > self.settings["clip_batch_size"]:
            raise ValueError("Batch size limit exceeded")

        outputs = [
            str(Path(task["output"]).resolve())
            for task in tasks
        ]

        if len(outputs) != len(set(outputs)):
            raise ValueError("Duplicate output paths")

        results = {}
        encoded_tasks = []
        encoded_indices = []

        with self.profiler.measure("encoding_wall"):
            encoding_results = list(
                self.encoding_executor.run(self.encode, tasks)
            )

        for result in encoding_results:
            if result.success:
                encoded_tasks.append(result.value)
                encoded_indices.append(result.index)
            else:
                results[result.index] = {
                    "success": False,
                    "encoded": False,
                    "task": tasks[result.index],
                    "stage": "encoding",
                    "error": result.error
                }

        with self.profiler.measure("quality_analysis_wall"):
            quality_results = list(
                self.quality_executor.run(
                    self.analyze, encoded_tasks
                )
            )

        for result in quality_results:
            index = encoded_indices[result.index]

            if result.success:
                results[index] = {
                    "success": True,
                    "encoded": True,
                    "value": result.value
                }
            else:
                cleanup_error = None

                try:
                    Path(tasks[index]["output"]).unlink(
                        missing_ok=True
                    )
                except OSError as error:
                    cleanup_error = str(error)

                results[index] = {
                    "success": False,
                    "encoded": True,
                    "task": tasks[index],
                    "stage": "quality_analysis",
                    "error": result.error,
                    "cleanup_error": cleanup_error
                }

        return [
            results[index]
            for index in range(len(tasks))
        ]
