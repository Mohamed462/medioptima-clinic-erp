"""Keep the test suite isolated from the developer's local demo database."""

from __future__ import annotations

import os
import tempfile
import uuid
from pathlib import Path


def pytest_configure(config) -> None:
    test_db = Path(tempfile.gettempdir()) / f"medioptima-pytest-{uuid.uuid4().hex}.db"
    os.environ["MEDIOPTIMA_DB_PATH"] = str(test_db)
    config._medioptima_test_db = test_db

    # Import only after setting MEDIOPTIMA_DB_PATH because the app captures it
    # when its database module is imported.
    from database.db import init_db, seed_sample_data_if_empty

    init_db(test_db)
    seed_sample_data_if_empty(test_db)


def pytest_unconfigure(config) -> None:
    test_db = getattr(config, "_medioptima_test_db", None)
    if not test_db:
        return
    for path in (test_db, Path(f"{test_db}-wal"), Path(f"{test_db}-shm")):
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
