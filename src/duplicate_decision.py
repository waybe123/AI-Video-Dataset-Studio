from src.duplicate_detector_v2 import find_temporal_overlap


def evaluate_duplicate(existing, incoming):

    if existing["sha256"] == incoming["sha256"]:
        return {
            "status": "duplicate",
            "duplicate": True,
            "requires_review": False,
            "reason": "Exact file duplicate",
            "similarity": 100.0,
            "coverage_incoming": 1.0
        }

    overlap = find_temporal_overlap(
        existing,
        incoming
    )

    result = {
        "status": "unique",
        "duplicate": False,
        "requires_review": False,
        "reason": "No significant overlap",
        "similarity": overlap["similarity"],
        "coverage_incoming": overlap["coverage_second"],
        "overlap": overlap
    }

    if not overlap["overlap_detected"]:
        return result

    result.update({
        "status": "review_required",
        "requires_review": True,
        "reason": (
            "Near duplicate"
            if overlap["coverage_second"] >= 0.95
            and overlap["similarity"] >= 97.0
            else "Partial temporal overlap"
        )
    })

    return result
