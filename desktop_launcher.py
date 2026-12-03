import os
import sys
import multiprocessing

from runtime_paths import (
    PROJECT_ROOT,
    configure_windows_environment,
    configure_windows_ffmpeg
)


def run_worker_mode():
    configure_windows_environment()
    configure_windows_ffmpeg()

    for stream in (sys.stdout, sys.stderr):
        if stream is not None:
            stream.reconfigure(
                encoding="utf-8",
                errors="replace",
                line_buffering=True
            )

    sys.argv = [sys.argv[0]] + sys.argv[2:]

    from backend.dataset_worker import main
    return main()


if __name__ == "__main__":
    multiprocessing.freeze_support()

    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        sys.exit(run_worker_mode())

    try:
        import threading
        import time
        import webbrowser

        from runtime_paths import (
            validate_windows_startup,
            find_available_port,
            show_startup_error
        )

        os.chdir(PROJECT_ROOT)
        validate_windows_startup()

        port = find_available_port()

        os.environ["DATASET_STUDIO_DESKTOP"] = "1"
        os.environ["DATASET_STUDIO_LOCAL_PORT"] = str(port)

        import uvicorn
        from backend.main import app
        url = f"http://127.0.0.1:{port}"

        config = uvicorn.Config(
            app,
            host="127.0.0.1",
            port=port,
            workers=1,
            proxy_headers=False,
            log_level="info"
        )

        server = uvicorn.Server(config)

        def open_browser():
            while not server.started:
                if server.should_exit:
                    return
                time.sleep(0.2)

            print("Application URL:", url)
            webbrowser.open(url)

        threading.Thread(
            target=open_browser,
            daemon=True
        ).start()

        server.run()

    except Exception as error:
        from runtime_paths import show_startup_error
        show_startup_error(str(error))
        sys.exit(1)
