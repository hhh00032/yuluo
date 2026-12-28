"""Shared pytest fixtures. All test data lives under pytest's D-drive basetemp."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")


@pytest.fixture(autouse=True)
def reset_ui_preferences():
    """Keep global language/theme state isolated between tests."""
    from yuluo.i18n import set_language
    from yuluo.ui import theme

    set_language("zh")
    theme.set_theme("light")
    yield
    set_language("zh")
    theme.set_theme("light")


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication(["pytest", "-platform", "offscreen"])
    yield app


@pytest.fixture
def paths(tmp_path):
    from yuluo.paths import AppPaths

    root = tmp_path / "runtime"
    for sub in ("data", "data/records", "data/audio", "data/logs", "models"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    return AppPaths(
        root=root,
        data_dir=root / "data",
        records_dir=root / "data" / "records",
        audio_dir=root / "data" / "audio",
        logs_dir=root / "data" / "logs",
        log_file=root / "data" / "logs" / "app.log",
        config_file=root / "data" / "config.json",
        models_dir=root / "models",
    )
