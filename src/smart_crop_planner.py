import math
from src.smart_crop_geometry import calculate_crop


def plan_static_crop(
    source_width,
    source_height,
    target_width,
    target_height,
    samples
):
    combined = []
    valid_samples = 0

    for sample in samples:
        objects = []

        for detection in sample.get("detections", []):
            confidence = float(detection["confidence"])

            if not math.isfinite(confidence):
                continue

            if not 0.25 <= confidence <= 1:
                continue

            objects.append(detection)

        if objects:
            valid_samples += 1
            combined.extend(objects)

    result = calculate_crop(
        source_width,
        source_height,
        target_width,
        target_height,
        combined
    )

    result["mode"] = "static"
    result["sample_count"] = len(samples)
    result["samples_with_detections"] = valid_samples
    result["total_detections"] = len(combined)

    result["detection_coverage"] = round(
        valid_samples / max(len(samples), 1),
        6
    )

    smart = result.get("retention_score")
    center = result.get("center_retention_score")

    result["retention_gain"] = (
        round(smart - center, 6)
        if smart is not None and center is not None
        else None
    )

    result["requires_review"] = bool(
        result["strategy"] != "no_crop"
        and (
            valid_samples == 0
            or result["detection_coverage"] < 0.5
            or (smart is not None and smart < 0.65)
        )
    )

    return result
