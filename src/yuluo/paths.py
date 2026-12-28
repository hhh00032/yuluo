"""All application paths. Source runs keep everything inside the repository;
the frozen build keeps everything beside the executable (D: on this machine)."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


@dataclass(frozen=True)
class AppPaths:
    root: Path
    data_dir: Path
    models_dir: Path
    config_file: Path
    records_dir: Path
    audio_dir: Path
    logs_dir: Path
    log_file: Path


def get_paths() -> AppPaths:
    if is_frozen():
        root = Path(sys.executable).resolve().parent
        default_data = root / "data"
        default_models = root / "models"
    else:
        root = Path(__file__).resolve().parents[2]
        default_data = root / ".runtime"
        default_models = root / "models"

    data_dir = Path(os.environ.get("YULUO_DATA_DIR") or default_data).resolve()
    models_dir = Path(os.environ.get("YULUO_MODELS_DIR") or default_models).resolve()
    return AppPaths(
        root=root,
        data_dir=data_dir,
        models_dir=models_dir,
        config_file=data_dir / "config.json",
        records_dir=data_dir / "records",
        audio_dir=data_dir / "audio",
        logs_dir=data_dir / "logs",
        log_file=data_dir / "logs" / "yuluo.log",
    )


def ensure_dirs(paths: AppPaths) -> None:
    for folder in (paths.data_dir, paths.records_dir, paths.audio_dir, paths.logs_dir):
        folder.mkdir(parents=True, exist_ok=True)
