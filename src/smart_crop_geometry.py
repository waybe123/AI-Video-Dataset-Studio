import math


def calculate_crop(
    source_width,
    source_height,
    target_width,
    target_height,
    detections
):
    if min(
        source_width,
        source_height,
        target_width,
        target_height
    ) < 2:
        raise ValueError("Invalid dimensions")

    target_ratio = target_width / target_height
    source_ratio = source_width / source_height

    if source_ratio > target_ratio:
        crop_height = source_height
        crop_width = int(crop_height * target_ratio)
    else:
        crop_width = source_width
        crop_height = int(crop_width / target_ratio)

    crop_width = max(2, crop_width // 2 * 2)
    crop_height = max(2, crop_height // 2 * 2)

    max_x = source_width - crop_width
    max_y = source_height - crop_height

    center_x = max_x / 2
    center_y = max_y / 2

    def make_result(x, y, strategy, score=None):
        x = int(max(0, min(max_x, x))) // 2 * 2
        y = int(max(0, min(max_y, y))) // 2 * 2

        return {
            "x": x,
            "y": y,
            "width": crop_width,
            "height": crop_height,
            "strategy": strategy,
            "retention_score": score,
            "source_width": source_width,
            "source_height": source_height
        }

    if max_x < 2 and max_y < 2:
        return make_result(0, 0, "no_crop")

    objects = []

    for detection in detections:
        x1, y1, x2, y2 = detection["box"]
        confidence = float(detection["confidence"])

        if not all(math.isfinite(v) for v in (
            x1, y1, x2, y2, confidence
        )):
            continue

        x1 = max(0, min(source_width, x1))
        x2 = max(0, min(source_width, x2))
        y1 = max(0, min(source_height, y1))
        y2 = max(0, min(source_height, y2))

        area = (x2 - x1) * (y2 - y1)

        if x2 <= x1 or y2 <= y1:
            continue

        area_ratio = area / (
            source_width * source_height
        )

        if confidence < 0.25 or area_ratio < 0.001:
            continue

        weight = confidence ** 2 * math.sqrt(area_ratio)

        objects.append({
            "box": (x1, y1, x2, y2),
            "area": area,
            "weight": weight
        })

    if not objects:
        return make_result(
            center_x, center_y, "center_fallback"
        )

    total_weight = sum(o["weight"] for o in objects)

    def retention(x, y):
        weighted = 0.0

        for obj in objects:
            x1, y1, x2, y2 = obj["box"]

            intersection_width = max(
                0,
                min(x + crop_width, x2) - max(x, x1)
            )

            intersection_height = max(
                0,
                min(y + crop_height, y2) - max(y, y1)
            )

            visible = (
                intersection_width * intersection_height
                / obj["area"]
            )

            weighted += obj["weight"] * visible

        return weighted / total_weight

    candidates = {(center_x, center_y)}

    for step in range(101):
        candidates.add((
            max_x * step / 100,
            max_y * step / 100
        ))

    for obj in objects:
        x1, y1, x2, y2 = obj["box"]

        x = (x1 + x2 - crop_width) / 2
        y = (y1 + y2 - crop_height) / 2

        candidates.add((
            max(0, min(max_x, x)),
            max(0, min(max_y, y))
        ))

    def objective(position):
        x, y = position

        distance = (
            abs(x - center_x) / max(max_x, 1)
            + abs(y - center_y) / max(max_y, 1)
        )

        return retention(x, y) - 0.03 * distance

    best_x, best_y = max(
        sorted(candidates),
        key=objective
    )

    result = make_result(
        best_x, best_y, "object_aware"
    )

    result["retention_score"] = round(
        retention(result["x"], result["y"]), 6
    )

    result["center_retention_score"] = round(
        retention(
            int(center_x) // 2 * 2,
            int(center_y) // 2 * 2
        ), 6
    )

    result["objects_considered"] = len(objects)

    return result
