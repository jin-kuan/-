from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile


def _bundle_root() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent.parent


def _app_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return _bundle_root()


def _can_write_to(path: Path) -> bool:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".write_test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def _data_root() -> Path:
    if _can_write_to(_app_root()):
        return _app_root()

    base = os.environ.get("LOCALAPPDATA")
    fallback = Path(base) if base else Path(tempfile.gettempdir())
    data_root = fallback / "SamplePlateInspection"
    data_root.mkdir(parents=True, exist_ok=True)
    return data_root


ROOT_DIR = _bundle_root()
APP_ROOT = _app_root()
DATA_ROOT = _data_root()
CONFIG_PATH = APP_ROOT / "config.json" if (APP_ROOT / "config.json").exists() else ROOT_DIR / "config.json"


def read_version(default: str = "dev-hough-fallback") -> str:
    for base in (APP_ROOT, ROOT_DIR):
        version_path = base / "VERSION"
        if version_path.exists():
            version = version_path.read_text(encoding="utf-8-sig").strip()
            if version:
                return version
    return default


DEFAULT_CONFIG = {
    "host": "0.0.0.0",
    "port": 5000,
    "max_upload_mb": 16,
    "records_retention_days": 30,
    "model_version": read_version(),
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
    config["model_version"] = read_version(str(config.get("model_version", DEFAULT_CONFIG["model_version"])))
    return config


def resolve_path(path_value: str) -> Path:
    path = Path(path_value)
    if path.is_absolute():
        return path
    external_path = APP_ROOT / path
    if external_path.exists():
        return external_path
    return ROOT_DIR / path
