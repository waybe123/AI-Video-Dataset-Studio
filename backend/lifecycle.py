import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from backend.instance_lock import BackendInstanceLock
from backend.startup_recovery import recover_backend_startup


@asynccontextmanager
async def backend_lifespan(app):
    from backend import job_api

    manager = job_api.manager
    controller = job_api.controller

    root = Path(manager.store.root).resolve()

    instance_lock = BackendInstanceLock(
        root / "backend.lock"
    )

    instance_lock.acquire()

    try:
        print("[Startup] Backend instance lock acquired", flush=True)

        recovery = await asyncio.to_thread(
            recover_backend_startup,
            manager.store
        )

        app.state.startup_recovery = recovery

        if not recovery["success"]:
            raise RuntimeError(
                f"Startup recovery failed: {recovery}"
            )

        print(
            "[Startup] Recovered jobs:",
            recovery["recovered_count"],
            flush=True
        )

        print("[Startup] Backend ready", flush=True)

        try:
            yield

        finally:
            print("[Shutdown] Stopping backend", flush=True)

            def shutdown_worker():
                with job_api.request_lock:
                    active = manager.get_active_job()

                    if active is not None:
                        controller.cancel(active["job_id"])

                    if not controller.wait(timeout=30):
                        raise RuntimeError(
                            "Worker shutdown timed out"
                        )

            await asyncio.to_thread(shutdown_worker)

            print("[Shutdown] Worker stopped", flush=True)

    finally:
        instance_lock.release()

        print(
            "[Lifecycle] Backend instance lock released",
            flush=True
        )
