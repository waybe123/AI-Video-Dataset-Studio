from backend.storage import (
    resolve_storage_path,
    is_video_file
)


def collect_selected_videos(root_id, selected_paths):
    if not isinstance(selected_paths, list) or not selected_paths:
        raise ValueError("No videos or folders selected")

    root = resolve_storage_path(root_id)
    collected = {}

    for relative_path in selected_paths:
        if not isinstance(relative_path, str):
            raise ValueError("Invalid selected path")

        target = resolve_storage_path(root_id, relative_path)

        if target.is_dir():
            candidates = target.rglob("*")
        elif is_video_file(target):
            candidates = [target]
        else:
            raise ValueError("Unsupported video file")

        for candidate in candidates:
            if candidate.is_symlink():
                continue

            resolved = candidate.resolve()

            if not resolved.is_relative_to(root):
                continue

            if not is_video_file(resolved):
                continue

            collected[resolved] = {
                "filename": resolved.name,
                "root_id": root_id,
                "path": resolved.relative_to(root).as_posix(),
                "size_bytes": resolved.stat().st_size
            }

    videos = sorted(
        collected.values(),
        key=lambda item: item["path"]
    )

    return {
        "root_id": root_id,
        "total_videos": len(videos),
        "total_size_bytes": sum(
            video["size_bytes"] for video in videos
        ),
        "videos": videos
    }
