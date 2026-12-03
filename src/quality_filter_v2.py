def evaluate_quality_v2(quality, expected_frames=None):
    rejected = []
    warnings = []

    def check(condition, message, target):
        if condition:
            target.append(message)

    if expected_frames is not None:
        check(
            quality["decoded_frames"] != expected_frames,
            "Incomplete video decoding",
            rejected
        )

    sharpness = quality["sharpness"]
    brightness = quality["brightness"]
    contrast = quality["contrast"]
    black = quality["black_frame_ratio"]
    frozen = quality["frozen_frame_ratio"]
    freeze_seconds = quality["longest_freeze_seconds"] or 0
    noise_p90 = quality["noise_p90"]
    noise_max = quality["noise_max"]
    noise_reliable = quality["noise_reliable"]

    border = quality["border_ratio"]

    if sharpness < 3:
        rejected.append("Severe blur")
    elif sharpness < 30:
        warnings.append("Possible blur")

    if brightness < 10 or brightness > 245:
        rejected.append("Extreme exposure")
    elif brightness < 45 or brightness > 210:
        warnings.append("Possible exposure problem")

    if contrast < 8:
        rejected.append("Severely low contrast")
    elif contrast < 20:
        warnings.append("Low contrast")

    check(
        quality["dark_pixels"] >= 0.55,
        "High dark pixel ratio",
        warnings
    )

    check(
        quality["bright_pixels"] >= 0.30,
        "High bright pixel ratio",
        warnings
    )

    if black >= 0.15:
        rejected.append("Excessive black frames")
    elif black >= 0.02:
        warnings.append("Black frames detected")

    if freeze_seconds >= 2 and frozen >= 0.50:
        rejected.append("Severe video freeze")
    elif freeze_seconds >= 0.5:
        warnings.append("Possible video freeze")

    if border >= 0.25:
        rejected.append("Excessive black borders")
    elif border >= 0.05:
        warnings.append("Black borders detected")

    if noise_reliable:
        if noise_p90 is not None and noise_max is not None:
            if noise_p90 >= 2.0 or noise_max >= 5.0:
                warnings.append("Possible image noise")
        else:
            warnings.append("Noise measurement unavailable")
    else:
        warnings.append("Insufficient noise analysis samples")

    status = (
        "rejected" if rejected else
        "review_required" if warnings else
        "accepted"
    )

    return {
        "status": status,
        "accepted": not rejected,
        "requires_review": bool(warnings) and not rejected,
        "rejection_reasons": rejected,
        "warnings": warnings,
        "adjusted_border_ratio": round(border, 4)
    }
