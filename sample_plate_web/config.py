from __future__ import annotations

import json
from pathlib import Path
import sys


def _bundle_root() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent.parent


def _app_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return _bundle_root()


ROOT_DIR = _bundle_root()
APP_ROOT = _app_root()
CONFIG_PATH = APP_ROOT / "config.json" if (APP_ROOT / "config.json").exists() else ROOT_DIR / "config.json"


DEFAULT_CONFIG = {
    "host": "0.0.0.0",
    "port": 5000,
    "max_upload_mb": 16,
    "records_retention_days": 30,
    "model_version": "dev-hough-fallback",
    "models": {
        "disc_detector": "trained_models/disc_detector.onnx",
        "defect_classifier": "trained_models/defect_classifier.onnx",
    },
    "count": {
        "confirmed_confidence": 0.62,
        "review_confidence": 0.35,
        "nms_distance_ratio": 0.55,
        "max_image_side": 1600,
    },
}


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        return DEFAULT_CONFIG.copy()

    with CONFIG_PATH.open("r", encoding="utf-8") as f:
        loaded = json.load(f)

    config = DEFAULT_CONFIG.copy()
    for key, value in loaded.items():
        if isinstance(value, dict) and isinstance(config.get(key), dict):
            nested = config[key].copy()
            nested.update(value)
            config[key] = nested
        else:
            config[key] = value
    return config


def resolve_path(path_value: str) -> Path:
    path = Path(path_value)
    if path.is_absolute():
        return path
    external_path = APP_ROOT / path
    if external_path.exists():
        return external_path
    return ROOT_DIR / path
