def evaluate_quality(quality, expected_frames=None):
    rejected = []
    warnings = []

    if expected_frames is not None:
        if quality["decoded_frames"] != expected_frames:
            rejected.append("Incomplete video decoding")

    if quality["brightness"] < 10:
        rejected.append("Extremely dark video")

    if quality["brightness"] > 245:
        rejected.append("Extremely bright video")

    if quality["contrast"] < 3:
        rejected.append("Extremely low contrast")

    if quality["sharpness"] < 150:
        warnings.append("Possible excessive blur")

    if quality["motion"] < 0.5:
        warnings.append("Very low motion")

    return {
        "accepted": not rejected,
        "rejection_reasons": rejected,
        "warnings": warnings,
        "requires_review": bool(warnings)
    }
