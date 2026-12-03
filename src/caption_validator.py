import re
from collections import Counter


def validate_caption(caption):
    reasons = []

    if not isinstance(caption, str):
        return {
            "valid": False,
            "reasons": ["Invalid caption type"]
        }

    caption = caption.strip()
    words = re.findall(r"[A-Za-z]+", caption.lower())
    word_count = len(words)
    unique_words = len(set(words))

    alphabetic_ratio = (
        sum(c.isalpha() for c in caption)
        / max(len(caption), 1)
    )

    repetition_ratio = (
        Counter(words).most_common(1)[0][1] / word_count
        if words else 0
    )

    if not caption:
        reasons.append("Empty caption")

    if caption and caption[-1] not in ".!?":
        reasons.append("Incomplete final sentence")

    if word_count < 20:
        reasons.append("Insufficient word count")

    if unique_words < 12:
        reasons.append("Insufficient vocabulary diversity")

    if alphabetic_ratio < 0.60:
        reasons.append("Excessive non-alphabetic characters")

    if repetition_ratio > 0.25:
        reasons.append("Excessive word repetition")

    if re.search(r"(.)\1{9,}", caption):
        reasons.append("Repeated character sequence")

    if re.search(
        r"\b(as an ai|i cannot describe|i can't describe|"
        r"unable to view|unable to access)\b",
        caption,
        re.IGNORECASE
    ):
        reasons.append("Non-descriptive model response")

    return {
        "valid": not reasons,
        "word_count": word_count,
        "unique_words": unique_words,
        "alphabetic_ratio": round(alphabetic_ratio, 4),
        "repetition_ratio": round(repetition_ratio, 4),
        "reasons": reasons
    }


def normalize_caption(caption):
    if not isinstance(caption, str):
        return caption

    caption = re.sub(r"\s+", " ", caption).strip()

    if caption and caption[-1] not in ".!?":
        endings = list(re.finditer(r"[.!?](?=\s|$)", caption))

        if endings:
            caption = caption[:endings[-1].end()].strip()

    return caption
