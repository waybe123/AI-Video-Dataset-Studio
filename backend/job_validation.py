from backend.video_selection import collect_selected_videos
from backend.storage import resolve_storage_path
from src.model_profile_engine import ModelProfileEngine


ALLOWED_CATEGORIES = frozenset({
    "automotive",
    "aviation",
    "marine",
    "architecture",
    "nature"
})


def validate_job_request(model_id, category, root_id, selected_paths):
    if not isinstance(model_id, str):
        raise ValueError("Invalid model ID")

    engine = ModelProfileEngine()
    engine.get_profile(model_id)

    if not isinstance(category, str) or category not in ALLOWED_CATEGORIES:
        raise ValueError("Unsupported category")

    selection = collect_selected_videos(
        root_id, selected_paths
    )

    if selection["total_videos"] == 0:
        raise ValueError("No supported videos found")

    video_paths = [
        str(resolve_storage_path(root_id, video["path"]))
        for video in selection["videos"]
    ]

    return {
        "model_id": model_id,
        "category": category,
        "video_paths": video_paths,
        "total_videos": len(video_paths),
        "total_size_bytes": selection["total_size_bytes"]
    }
