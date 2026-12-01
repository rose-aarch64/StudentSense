"""Removes the data folder the test run made in the temp directory when it ends.

`conftest.py` points `SURFSENSE_LOCAL_DATA_DIR` at a new folder per process and
nothing deleted it, so every run left one per xdist worker. A folder the developer
named themselves is not under this prefix and is never touched.
"""

import os
import shutil
import tempfile
from pathlib import Path

import pytest

PREFIX = "surfsense-tests-"


@pytest.hookimpl(trylast=True)
def pytest_unconfigure(config: pytest.Config) -> None:
    data = Path(os.environ.get("SURFSENSE_LOCAL_DATA_DIR", ""))
    if data.name.startswith(PREFIX) and data.parent == Path(tempfile.gettempdir()):
        shutil.rmtree(data, ignore_errors=True)
