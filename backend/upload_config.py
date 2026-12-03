from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

UPLOAD_ROOT = PROJECT_ROOT / "uploads"

UPLOAD_CHUNK_SIZE = 8 * 1024 * 1024

MAX_FILE_SIZE = 20 * 1024**3

MIN_FREE_DISK_SPACE = 10 * 1024**3

MAX_FILES_PER_UPLOAD = 500

MAX_REQUEST_SIZE = 20 * 1024**3 + 64 * 1024**2
