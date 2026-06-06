from __future__ import annotations

from sample_plate_engine.managers.model_manager import ModelManager
from sample_plate_engine.classifiers.svm_classifier import SvmDefectClassifier
from sample_plate_engine.detectors.hough_fallback import DiscCandidate
from sample_plate_engine.pipeline.count_pipeline import CountPipeline
from sample_plate_engine.pipeline.render_result import render_defect_result
import cv2
import numpy as np
import time


class DefectPipeline:
    def __init__(self, config: dict, model_manager: ModelManager, count_pipeline: CountPipeline) -> None:
        self.config = config
        self.model_manager = model_manager
        self.count_pipeline = count_pipeline
        self.classifier = SvmDefectClassifier(model_manager.defect_classifier_path)

    def run(self, image_bytes: bytes) -> dict:
        started = time.perf_counter()
        image = self.count_pipeline.decode_image(image_bytes)
        result = self.count_pipeline.run(image_bytes)
        confirmed = [_candidate_from_dict(item) for item in result["detections"]["confirmed"]]
        review = [_candidate_from_dict(item) for item in result["detections"]["review"]]

        if not _is_yellow_defect_scene(image):
            result["warnings"].append("defect_classifier_skipped_non_yellow_scene")
            good, bad = confirmed, []
        elif self.classifier.available:
            try:
                good, bad = self.classifier.classify(image, confirmed)
                result["warnings"].append("defect_classifier_svm")
            except Exception as exc:  # noqa: BLE001
                result["warnings"].append(f"defect_classifier_svm_failed_marking_all_confirmed_good:{type(exc).__name__}")
                good, bad = confirmed, []
        else:
            result["warnings"].append("defect_classifier_model_missing_marking_review_as_suspect")
            good, bad = confirmed, []

        result["good"] = len(good)
        result["bad"] = len(bad)
        result["suspect"] = len(review)
        result["marked_image"] = render_defect_result(image.copy(), good, bad, review, result["warnings"])
        result["processing_time_ms"] = int((time.perf_counter() - started) * 1000)
        return result


def _candidate_from_dict(item: dict) -> DiscCandidate:
    return DiscCandidate(
        x=float(item["x"]),
        y=float(item["y"]),
        r=float(item["r"]),
        confidence=float(item["confidence"]),
        source=str(item.get("source", "unknown")),
        review_reason=str(item.get("review_reason", "")),
    )


def _is_yellow_defect_scene(image) -> bool:
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    hue = hsv[:, :, 0]
    sat = hsv[:, :, 1]
    val = hsv[:, :, 2]
    yellow = (hue >= 12) & (hue <= 35) & (sat >= 80) & (val >= 60)
    return float(np.mean(yellow)) >= 0.25
