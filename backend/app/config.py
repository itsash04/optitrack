from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./optitrack.db",
)
APP_NAME = "OptiTrack API"
APP_VERSION = "0.7.0"
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_ROWS_PER_UPLOAD = 50_000
