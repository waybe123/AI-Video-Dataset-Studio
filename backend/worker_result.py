from pathlib import Path
from zipfile import is_zipfile


def validate_worker_result(result, output_dir):
    output_dir = Path(output_dir).resolve()

    if not isinstance(result, dict):
        raise ValueError("Invalid worker result")

    status = result.get("status")

    if status not in (
        "completed",
        "partial_success",
        "no_exported_clips"
    ):
        raise ValueError("Invalid result status")

    report_path = Path(result["report_path"]).resolve()

    if report_path != output_dir / "report.json":
        raise ValueError("Invalid report location")

    if not report_path.is_file():
        raise ValueError("Missing worker report")

    statistics = result.get("statistics")

    if not isinstance(statistics, dict):
        raise ValueError("Invalid worker statistics")

    exported = statistics.get("exported_clips")

    if type(exported) is not int or exported < 0:
        raise ValueError("Invalid exported clip count")

    archive = result.get("archive")

    if status == "no_exported_clips":
        if exported != 0 or archive is not None:
            raise ValueError("Inconsistent empty dataset result")

    else:
        if exported == 0 or not isinstance(archive, dict):
            raise ValueError("Missing dataset archive")

        archive_path = Path(archive["archive"]).resolve()

        if not archive_path.is_relative_to(output_dir):
            raise ValueError("Archive outside job directory")

        if (
            not archive_path.is_file()
            or archive_path.suffix.lower() != ".zip"
            or not is_zipfile(archive_path)
        ):
            raise ValueError("Invalid dataset ZIP")

    return result
