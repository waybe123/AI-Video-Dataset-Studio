import math


def plan_clips(scenes, min_duration=3.0, max_duration=5.0):
    if not 0 < min_duration <= max_duration:
        raise ValueError("Invalid duration limits")

    clips = []

    for scene in scenes:
        duration = scene["duration"]

        if duration < min_duration:
            continue

        count = math.ceil(duration / max_duration)

        if duration / count < min_duration:
            count = int(duration // min_duration)

        clip_duration = min(duration / count, max_duration)

        for index in range(count):
            start = scene["start_time"] + index * clip_duration
            end = min(start + clip_duration, scene["end_time"])

            clips.append({
                "clip_id": len(clips) + 1,
                "scene_id": scene["scene_id"],
                "start_time": round(start, 6),
                "end_time": round(end, 6),
                "duration": round(end - start, 6)
            })

    return clips


def plan_model_clips(scenes, settings):
    fps = settings["fps"]
    buckets = sorted(set(settings["frame_buckets"]), reverse=True)

    if fps <= 0 or not buckets or min(buckets) <= 0:
        raise ValueError("Invalid model settings")

    clips = []

    for scene in scenes:
        start = scene["start_time"]
        end = scene["end_time"]

        while True:
            remaining = end - start
            available_frames = math.floor(remaining * fps + 1e-8)

            target_frames = next(
                (n for n in buckets if n <= available_frames),
                None
            )

            if target_frames is None:
                break

            duration = target_frames / fps
            clip_end = start + duration

            clips.append({
                "clip_id": len(clips) + 1,
                "scene_id": scene["scene_id"],
                "start_time": round(start, 9),
                "end_time": round(clip_end, 9),
                "duration": round(duration, 9),
                "target_frames": target_frames,
                "target_fps": fps,
                "target_width": settings["width"],
                "target_height": settings["height"],
                "model_id": settings["model_id"]
            })

            start = clip_end

    return clips
