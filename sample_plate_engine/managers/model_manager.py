from __future__ import annotations

from sample_plate_web.config import resolve_path


class ModelManager:
    def __init__(self, config: dict) -> None:
        self.config = config
        self.model_version = config.get("model_version", "unknown")
        self.disc_detector_path = resolve_path(config["models"]["disc_detector"])
        self.defect_classifier_path = resolve_path(config["models"]["defect_classifier"])

    def status(self) -> dict:
        return {
            "model_version": self.model_version,
            "disc_detector": {
                "path": str(self.disc_detector_path),
                "exists": self.disc_detector_path.exists(),
                "runtime": "ultralytics_yolo_pt",
            },
            "defect_classifier": {
                "path": str(self.defect_classifier_path),
                "exists": self.defect_classifier_path.exists(),
                "runtime": "opencv_svm_xml",
            },
            "fallback": "opencv_hough",
        }
