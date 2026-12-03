import shutil
from pathlib import Path


def cleanup_worker_output(config_path, status):
    worker_dir = Path(config_path).resolve().parent
    output_dir = worker_dir / "output"

    if status in {"cancelled", "failed"}:
        targets = [output_dir]

    elif status == "no_exported_clips":
        targets = [
            output_dir / "work",
            output_dir / "dataset"
        ]

    elif status in {"completed", "partial_success"}:
        targets = [output_dir / "work"]

    else:
        raise ValueError("Cannot clean an active job")

    removed = []
    errors = []

    for target in targets:
        try:
            if target.is_symlink():
                raise ValueError("Symbolic link cleanup blocked")

            if not target.resolve().is_relative_to(worker_dir):
                raise ValueError("Unsafe cleanup path")

            if target.exists():
                shutil.rmtree(target)
                removed.append(str(target))

        except (OSError, ValueError) as error:
            errors.append({
                "path": str(target),
                "error": str(error)
            })

    return {
        "success": not errors,
        "removed": removed,
        "errors": errors
    }
