from backend.job_record import JobRecord
from backend.job_states import JobStatus, is_active


def recover_interrupted_jobs(store):
    history = store.list_records()

    recovered = []
    unchanged = []
    errors = list(history["errors"])

    for data in history["records"]:
        try:
            job = JobRecord.from_dict(data)

            if not is_active(job.status):
                unchanged.append(job.job_id)
                continue

            job.transition(JobStatus.FAILED)

            job.current_stage = "interrupted"
            job.error = (
                "Dataset processing was interrupted "
                "by an unexpected backend shutdown"
            )
            job.archive_path = None

            store.save(job)
            recovered.append(job.job_id)

        except (ValueError, TypeError, OSError) as error:
            errors.append({
                "job_id": data.get("job_id"),
                "error": str(error)
            })

    return {
        "recovered_count": len(recovered),
        "unchanged_count": len(unchanged),
        "recovered_jobs": recovered,
        "unchanged_jobs": unchanged,
        "errors": errors
    }
