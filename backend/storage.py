from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

STORAGE_ROOTS = {
    "datasets": PROJECT_ROOT / "datasets",
    "uploads": PROJECT_ROOT / "uploads"
}

VIDEO_EXTENSIONS = {
    ".mp4", ".mov", ".mkv", ".avi", ".webm"
}


def resolve_storage_path(root_id, relative_path=""):
    if root_id not in STORAGE_ROOTS:
        raise ValueError("Unsupported storage root")

    root = STORAGE_ROOTS[root_id].resolve()
    target = (root / relative_path).resolve()

    if not target.is_relative_to(root):
        raise ValueError("Access outside storage root is forbidden")

    if not target.exists():
        raise FileNotFoundError("Storage path does not exist")

    return target


def is_video_file(path):
    path = Path(path)

    return (
        path.is_file()
        and path.suffix.lower() in VIDEO_EXTENSIONS
    )


def list_storage(root_id, relative_path=""):
    root = resolve_storage_path(root_id)
    folder = resolve_storage_path(root_id, relative_path)

    if not folder.is_dir():
        raise ValueError("Selected path is not a directory")

    entries = []

    for entry in folder.iterdir():
        try:
            if entry.is_symlink():
                continue

            resolved = entry.resolve()

            if not resolved.is_relative_to(root):
                continue

            if entry.is_dir():
                entry_type = "directory"
                size_bytes = None
            elif is_video_file(entry):
                entry_type = "video"
                size_bytes = entry.stat().st_size
            else:
                continue

            entries.append({
                "name": entry.name,
                "path": entry.relative_to(root).as_posix(),
                "type": entry_type,
                "size_bytes": size_bytes
            })

        except (OSError, ValueError):
            continue

    entries.sort(
        key=lambda item: (
            item["type"] != "directory",
            item["name"].lower()
        )
    )

    return {
        "root_id": root_id,
        "current_path": folder.relative_to(root).as_posix(),
        "entries": entries
    }
