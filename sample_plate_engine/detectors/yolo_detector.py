from __future__ import annotations

from pathlib import Path
import os
import tempfile

import numpy as np

from sample_plate_engine.detectors.hough_fallback import DiscCandidate


class YoloDetector:
    """Ultralytics YOLO detector adapter."""

    def __init__(self, model_path: Path) -> None:
        self.model_path = model_path
        self._model = None

    @property
    def available(self) -> bool:
        return self.model_path.exists()

    def detect(self, image: np.ndarray) -> list[DiscCandidate]:
        model = self._get_model()
        results = model.predict(image, conf=0.25, iou=0.45, verbose=False)
        candidates: list[DiscCandidate] = []
        for result in results:
            boxes = result.boxes
            if boxes is None or len(boxes) == 0:
                continue
            xyxy = boxes.xyxy.cpu().numpy()
            confs = boxes.conf.cpu().numpy()
            for (x1, y1, x2, y2), conf in zip(xyxy, confs):
                cx = float((x1 + x2) / 2.0)
                cy = float((y1 + y2) / 2.0)
                radius = float(min(x2 - x1, y2 - y1) / 2.0)
                if radius > 0:
                    candidates.append(DiscCandidate(cx, cy, radius, float(conf), source="yolo"))
        return candidates

    def _get_model(self):
        if self._model is None:
            config_dir = Path(os.environ.get("YOLO_CONFIG_DIR") or Path(tempfile.gettempdir()) / "sample_plate_ultralytics")
            config_dir.mkdir(parents=True, exist_ok=True)
            os.environ.setdefault("YOLO_CONFIG_DIR", str(config_dir))
            try:
                from ultralytics import YOLO
            except ImportError as exc:
                raise RuntimeError("ultralytics_not_installed") from exc
            self._model = YOLO(str(self.model_path))
        return self._model
