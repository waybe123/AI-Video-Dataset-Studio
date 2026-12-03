from src.video_integrity import validate_video_integrity
from pathlib import Path
import os
import cv2
import torch

from src.hardware_profile import detect_hardware
from src.performance_profiler import PerformanceProfiler
from src.combined_video_probe import analyze_video
from src.parallel_clip_processor import ParallelClipProcessor

from src.video_inspector import inspect_video
from src.vfr_detector import detect_vfr
from src.video_normalizer import normalize_video
from src.scene_detector import detect_scenes
from src.clip_planner import plan_model_clips
from src.video_processor import process_model_clip
from src.quality_analyzer_v2 import analyze_quality_v2 as analyze_quality
from src.quality_filter_v2 import evaluate_quality_v2 as evaluate_quality
from src.duplicate_detector_v2 import video_fingerprint_v2
from src.duplicate_index import DuplicateIndex
from src.duplicate_decision import evaluate_duplicate
from src.caption_generator import CaptionGenerator
from src.smart_crop_service import SmartCropService
from src.model_profile_engine import ModelProfileEngine
from src.dataset_exporter import DatasetExporter


class DatasetPipeline:
    CATEGORIES = (
        "automotive",
        "aviation",
        "marine",
        "architecture",
        "nature"
    )

    def __init__(
        self, model_id, category, output_dir,
        use_gpu=True, parallel=True
    ):
        category = category.lower().strip()

        if category not in self.CATEGORIES:
            raise ValueError(f"Unsupported category: {category}")

        self.engine = ModelProfileEngine()
        self.profile = self.engine.get_profile(model_id)
        self.model_id = model_id
        self.category = category
        self.output_dir = Path(output_dir).resolve()
        self.use_gpu = use_gpu
        self.parallel = bool(parallel)
        self.hardware = detect_hardware()
        self.parallel_settings = dict(
            self.hardware["recommended"]
        )

        if not self.parallel:
            self.parallel_settings.update({
                "encoding_workers": 1,
                "quality_workers": 1,
                "max_pending_encoding": 1,
                "max_pending_quality": 1,
                "clip_batch_size": 1
            })

        if not self.use_gpu:
            self.parallel_settings["encoding_workers"] = 1
            self.parallel_settings["max_pending_encoding"] = 1

        self.parallel_processor = ParallelClipProcessor(
            self.parallel_settings,
            use_gpu=self.use_gpu
        )

        self.output_dir.mkdir(parents=True, exist_ok=False)

        self.work_dir = self.output_dir / "work"
        self.work_dir.mkdir()

        self.exporter = DatasetExporter(
            model_id,
            self.output_dir / "dataset"
        )

        self.caption_generator = None
        self.smart_crop_service = SmartCropService(use_gpu=use_gpu)
        self.duplicate_index = DuplicateIndex()

        self.stats = {
            "input_videos": 0,
            "vfr_detected": 0,
            "vfr_normalized": 0,
            "detected_scenes": 0,
            "planned_clips": 0,
            "processed_clips": 0,
            "smart_crop_applied": 0,
            "smart_crop_skipped": 0,
            "smart_crop_review": 0,
            "smart_crop_fallback": 0,
            "quality_rejected": 0,
            "quality_review": 0,
            "duplicates": 0,
            "duplicate_review": 0,
            "exported_clips": 0,
            "failed": 0
        }

        self.errors = []
        self.profiler = PerformanceProfiler()

    def prepare_video(self, video_path):
        self.stats["input_videos"] += 1

        from runtime_paths import prepare_safe_video_path

        original_source = str(Path(video_path).resolve())
        video_path = prepare_safe_video_path(video_path, self.work_dir)

        info = inspect_video(video_path)

        with self.profiler.measure("combined_video_probe"):
            analysis = analyze_video(video_path)

        integrity = analysis["integrity"]

        if not integrity["valid"]:
            raise ValueError(
                "Video integrity check failed: "
                + "; ".join(integrity["errors"])
            )

        timing = analysis["timing"]

        if timing["is_vfr"]:
            self.stats["vfr_detected"] += 1

        normalized_path = self.work_dir / (
            f"normalized_{self.stats['input_videos']:05d}.mp4"
        )

        normalization = normalize_video(
            video_path,
            normalized_path,
            is_vfr=timing["is_vfr"],
            target_fps=60,
            use_gpu=self.use_gpu,
            source_timing=timing
        )

        processing_source = normalization["path"]

        if normalization["normalized"]:
            self.stats["normalized_videos"] = (
                self.stats.get("normalized_videos", 0) + 1
            )

            reasons = self.stats.setdefault(
                "normalization_reasons", {}
            )

            for reason in normalization["reasons"]:
                reasons[reason] = reasons.get(reason, 0) + 1

            processing_info = inspect_video(processing_source)
        else:
            processing_info = info

        if timing["is_vfr"] and normalization["normalized"]:
            self.stats["vfr_normalized"] += 1

        orientation = processing_info["display_orientation"]

        if orientation not in self.profile["resolutions"]:
            orientation = "landscape"

        settings = self.engine.get_processing_settings(
            self.model_id,
            orientation
        )

        scenes = detect_scenes(processing_source)
        self.stats["detected_scenes"] += len(scenes)

        clips = plan_model_clips(scenes, settings)
        self.stats["planned_clips"] += len(clips)

        return {
            "source": processing_source,
            "original_source": original_source,
            "vfr_normalized": (
                timing["is_vfr"] and normalization["normalized"]
            ),
            "metadata": info,
            "processing_metadata": processing_info,
            "normalization": normalization,
            "settings": settings,
            "scenes": scenes,
            "clips": clips
        }

    def prepare_clip_task(self, source, clip):
        clip_name = (
            f"video_{self.stats['input_videos']:05d}_"
            f"clip_{clip['clip_id']:05d}.mp4"
        )

        output = self.work_dir / clip_name
        clip = dict(clip)

        with self.profiler.measure("smart_crop"):
            crop_result = self.smart_crop_service.plan(
                source,
                clip,
                self.category
            )

        if crop_result["enabled"]:
            clip["smart_crop"] = crop_result["crop"]
            self.stats["smart_crop_applied"] += 1
        else:
            self.stats["smart_crop_skipped"] += 1

        if crop_result["requires_review"]:
            self.stats["smart_crop_review"] += 1

        if crop_result["reason"] == "analysis_failed_center_fallback":
            self.stats["smart_crop_fallback"] += 1

        return {
            "source": source,
            "output": output,
            "clip": clip,
            "crop_result": crop_result
        }

    def complete_processed_clip(self, processed):
        task = processed["task"]
        metadata = processed["metadata"]
        clip = task["clip"]

        metadata["smart_crop_analysis"] = task["crop_result"]
        metadata["quality"] = processed["quality"]
        metadata["category"] = self.category
        metadata["source_filename"] = Path(task["source"]).name
        metadata["start_time"] = clip["start_time"]
        metadata["end_time"] = clip["end_time"]

        return {
            "path": processed["path"],
            "metadata": metadata,
            "quality": processed["quality"]
        }

    def process_single_clip(self, source, clip):
        task = self.prepare_clip_task(source, clip)

        encoded = self.parallel_processor.encode(task)
        self.stats["processed_clips"] += 1

        processed = self.parallel_processor.analyze(encoded)

        return self.complete_processed_clip(processed)

    def check_duplicate(self, video_path):
        fingerprint = video_fingerprint_v2(video_path)
        candidates = self.duplicate_index.search(fingerprint)

        reviews = []

        for video_id in candidates:
            previous = self.duplicate_index.fingerprints[video_id]

            result = evaluate_duplicate(
                previous,
                fingerprint
            )

            result["matched_file"] = previous["filename"]
            result["matched_id"] = video_id

            if result["duplicate"]:
                self.stats["duplicates"] += 1
                return result

            if result["requires_review"]:
                reviews.append(result)

        return {
            "duplicate": False,
            "requires_review": bool(reviews),
            "status": (
                "review_required" if reviews else "unique"
            ),
            "matches": reviews,
            "candidate_count": len(candidates),
            "fingerprint": fingerprint
        }

    def export_clip(self, processed):
        video_path = processed["path"]
        metadata = processed["metadata"]

        quality_result = evaluate_quality(
            processed["quality"],
            expected_frames=metadata["frames"]
        )

        metadata["quality_filter"] = quality_result

        if not quality_result["accepted"]:
            self.stats["quality_rejected"] += 1
            return {
                "status": "quality_rejected",
                "details": quality_result
            }

        if quality_result["requires_review"]:
            self.stats["quality_review"] += 1

        with self.profiler.measure("duplicate_check"):
            duplicate = self.check_duplicate(video_path)

        if duplicate["duplicate"]:
            return {
                "status": "duplicate",
                "details": duplicate
            }

        metadata["duplicate_filter"] = {
            key: value
            for key, value in duplicate.items()
            if key != "fingerprint"
        }

        self.smart_crop_service.before_caption()

        if self.caption_generator is None:
            with self.profiler.measure("caption_model_loading"):
                self.caption_generator = CaptionGenerator()

        with self.profiler.measure("caption_generation"):
            caption_result = self.caption_generator.generate(
                video_path
            )

        metadata["caption_model"] = caption_result["model"]
        metadata["caption_seconds"] = (
            caption_result["processing_seconds"]
        )

        metadata["caption_gpu_profile"] = caption_result["gpu_profile"]
        metadata["caption_quantization"] = caption_result["quantization"]
        metadata["caption_validation"] = caption_result["validation"]
        metadata["caption_attempt_count"] = caption_result["attempt_count"]
        metadata["caption_recovered"] = caption_result["recovered"]
        metadata["caption_max_frames"] = caption_result["max_frames"]
        metadata["caption_max_tokens"] = caption_result["max_tokens"]
        metadata["caption_previous_errors"] = caption_result["previous_errors"]

        metadata["caption_normalized"] = caption_result["caption_normalized"]
        metadata["caption_initial_gpu_profile"] = (
            self.caption_generator.initial_profile
        )
        metadata["caption_model_load_attempts"] = (
            self.caption_generator.load_attempt_count
        )
        metadata["caption_model_load_recovered"] = (
            self.caption_generator.load_recovered
        )
        metadata["caption_model_load_errors"] = (
            self.caption_generator.load_errors
        )

        metadata.pop("path", None)

        with self.profiler.measure("clip_export"):
            record = self.exporter.add_clip(
                video_path,
                caption_result["caption"],
                metadata
            )

        video_id = (
            f"clip_{self.stats['exported_clips'] + 1:06d}"
        )

        self.duplicate_index.add(
            video_id,
            duplicate["fingerprint"]
        )

        if duplicate["requires_review"]:
            self.stats["duplicate_review"] += 1
        self.stats["exported_clips"] += 1

        return {
            "status": "exported",
            "record": record
        }

    def attach_source_metadata(self, processed, prepared, video_path):
        processed["metadata"]["source_filename"] = Path(video_path).name
        processed["metadata"]["vfr_normalized"] = prepared["vfr_normalized"]

        normalization = prepared["normalization"]

        processed["metadata"]["normalization"] = {
            key: value
            for key, value in normalization.items()
            if key != "path"
        }

        metadata_fields = (
            "width",
            "height",
            "fps",
            "duration",
            "codec",
            "rotation",
            "display_width",
            "display_height",
            "display_orientation",
            "display_aspect_ratio",
            "sample_aspect_ratio",
            "pixel_format",
            "bit_depth",
            "dynamic_range",
            "color_space",
            "color_transfer",
            "color_primaries",
            "color_range",
            "start_time",
            "time_base"
        )

        processed["metadata"]["source_metadata"] = {
            key: prepared["metadata"].get(key)
            for key in metadata_fields
        }

        processed["metadata"]["processing_metadata"] = {
            key: prepared["processing_metadata"].get(key)
            for key in metadata_fields
        }


        return processed

    def process_video(self, video_path):
        try:
            with self.profiler.measure("video_preparation"):
                prepared = self.prepare_video(video_path)
        except Exception as error:
            self.stats["failed"] += 1
            self.errors.append({
                "source": Path(video_path).name,
                "stage": "prepare_video",
                "error": str(error)
            })
            return []

        results = []

        batch_size = self.parallel_settings["clip_batch_size"]
        clips = prepared["clips"]

        for offset in range(0, len(clips), batch_size):
            batch = clips[offset:offset + batch_size]
            tasks = []

            for clip in batch:
                try:
                    tasks.append(
                        self.prepare_clip_task(
                            prepared["source"], clip
                        )
                    )
                except Exception as error:
                    self.stats["failed"] += 1
                    self.errors.append({
                        "source": Path(video_path).name,
                        "clip_id": clip["clip_id"],
                        "stage": "smart_crop_planning",
                        "error": str(error)
                    })

            self.smart_crop_service.before_caption()

            try:
                with self.profiler.measure("batch_processing_wall"):
                    batch_results = self.parallel_processor.process_batch(
                        tasks
                    )

                    if len(batch_results) != len(tasks):
                        raise RuntimeError("Batch result count mismatch")

            except Exception as error:
                for task in tasks:
                    cleanup_error = None

                    try:
                        Path(task["output"]).unlink(missing_ok=True)
                    except OSError as cleanup:
                        cleanup_error = str(cleanup)

                    self.stats["failed"] += 1
                    self.errors.append({
                        "source": Path(video_path).name,
                        "clip_id": task["clip"]["clip_id"],
                        "stage": "batch_processing",
                        "error": str(error),
                        "cleanup_error": cleanup_error
                    })

                continue

            for task, outcome in zip(tasks, batch_results):
                clip = task["clip"]

                if outcome["encoded"]:
                    self.stats["processed_clips"] += 1

                if not outcome["success"]:
                    self.stats["failed"] += 1
                    self.errors.append({
                        "source": Path(video_path).name,
                        "clip_id": clip["clip_id"],
                        "stage": outcome["stage"],
                        "error": outcome["error"],
                        "cleanup_error": outcome.get("cleanup_error")
                    })
                    continue

                try:
                    processed = self.complete_processed_clip(
                        outcome["value"]
                    )

                    processed = self.attach_source_metadata(
                        processed, prepared, video_path
                    )

                    result = self.export_clip(processed)
                    results.append(result)

                    print(
                        f"{Path(video_path).name} | "
                        f"Clip {clip['clip_id']} | "
                        f"{result['status']}",
                        flush=True
                    )

                except Exception as error:
                    self.stats["failed"] += 1
                    self.errors.append({
                        "source": Path(video_path).name,
                        "clip_id": clip["clip_id"],
                        "stage": "export_clip",
                        "error": str(error)
                    })

        return results

    def configure_runtime(self):
        settings = self.parallel_settings

        os.environ["VIDEO_PROCESSOR_THREADS"] = str(
            settings["ffmpeg_threads"]
        )

        cv2.setNumThreads(
            settings["opencv_threads"]
        )

        torch.set_num_threads(
            settings["torch_cpu_threads"]
        )

        return {
            "ffmpeg_threads": int(
                os.environ["VIDEO_PROCESSOR_THREADS"]
            ),
            "opencv_threads": cv2.getNumThreads(),
            "torch_cpu_threads": torch.get_num_threads(),
            "encoding_workers": settings["encoding_workers"],
            "quality_workers": settings["quality_workers"],
            "clip_batch_size": settings["clip_batch_size"]
        }

    def run(self, video_paths, progress_callback=None):
        import json
        import time

        start = time.perf_counter()
        video_paths = list(video_paths)
        total_videos = len(video_paths)

        def emit_progress(progress, stage, processed):
            if progress_callback is not None:
                progress_callback({
                    "progress": round(progress, 2),
                    "stage": stage,
                    "processed_videos": processed,
                    "total_videos": total_videos,
                    "exported_clips": self.stats["exported_clips"]
                })

        emit_progress(0, "initializing", 0)
        runtime = self.configure_runtime()

        print(
            "Runtime configuration:",
            json.dumps(runtime),
            flush=True
        )


        try:
            for index, video_path in enumerate(video_paths):
                emit_progress(
                    90 * index / total_videos,
                    "processing_video", index
                )
                print(
                    f"\nProcessing: {Path(video_path).name}",
                    flush=True
                )
                self.process_video(video_path)
                emit_progress(
                    90 * (index + 1) / total_videos,
                    "video_processed", index + 1
                )

        finally:
            try:
                self.smart_crop_service.release()
            finally:
                if self.caption_generator is not None:
                    try:
                        self.caption_generator.release()
                    finally:
                        self.caption_generator = None

        emit_progress(92, "finalizing", total_videos)

        report = {
            "model": self.profile["name"],
            "category": self.category,
            "statistics": self.stats,
            "parallel_enabled": self.parallel,
            "hardware_profile": self.hardware,
            "runtime_configuration": runtime,
            "errors": self.errors,
            "processing_seconds": round(
                time.perf_counter() - start, 2
            )
        }

        if self.stats["exported_clips"] > 0:
            with self.profiler.measure("dataset_finalize"):
                self.exporter.finalize()

            emit_progress(95, "creating_archive", total_videos)

            with self.profiler.measure("zip_creation"):
                report["archive"] = self.exporter.create_zip()
            report["status"] = (
                "partial_success"
                if self.errors else "completed"
            )
        else:
            report["status"] = "no_exported_clips"

        report["performance_profile"] = self.profiler.summary()
        report["parallel_performance_profile"] = (
            self.parallel_processor.profiler.summary()
        )
        report["end_to_end_seconds"] = round(
            time.perf_counter() - start, 3
        )

        (self.output_dir / "report.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )

        emit_progress(100, report["status"], total_videos)

        return report
