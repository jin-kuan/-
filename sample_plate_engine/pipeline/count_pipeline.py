from __future__ import annotations

import time

import cv2
import numpy as np

from sample_plate_engine.detectors.hough_fallback import DiscCandidate, HoughFallbackDetector
from sample_plate_engine.detectors.yolo_detector import YoloDetector
from sample_plate_engine.managers.model_manager import ModelManager
from sample_plate_engine.pipeline.render_result import render_count_result


class CountPipeline:
    def __init__(self, config: dict, model_manager: ModelManager) -> None:
        self.config = config
        self.model_manager = model_manager
        self.hough_detector = HoughFallbackDetector()
        self.yolo_detector = YoloDetector(model_manager.disc_detector_path)

    def run(self, image_bytes: bytes) -> dict:
        started = time.perf_counter()
        image = self._decode_image(image_bytes)
        resized, scale = self._resize_for_detection(image)

        warnings = []
        candidates = self._detect(resized, warnings)
        candidates = self._deduplicate(candidates)
        confirmed, review = self._gate(candidates, resized.shape[:2])

        confirmed = self._restore_scale(confirmed, scale)
        review = self._restore_scale(review, scale)
        marked_image = render_count_result(image.copy(), confirmed, review, warnings)
        processing_time_ms = int((time.perf_counter() - started) * 1000)

        if not confirmed and not review:
            warnings.append("no_disc_candidates_detected")
        if len(review) > max(3, len(confirmed) * 0.15):
            warnings.append("many_review_candidates_manual_check_recommended")

        return {
            "confirmed_count": len(confirmed),
            "review_count": len(review),
            "good": len(confirmed),
            "bad": 0,
            "suspect": len(review),
            "warnings": warnings,
            "model_version": self.model_manager.model_version,
            "processing_time_ms": processing_time_ms,
            "detections": {
                "confirmed": [candidate.to_dict() for candidate in confirmed],
                "review": [candidate.to_dict() for candidate in review],
            },
            "marked_image": marked_image,
        }

    def decode_image(self, image_bytes: bytes) -> np.ndarray:
        return self._decode_image(image_bytes)

    def _detect(self, image: np.ndarray, warnings: list[str]) -> list[DiscCandidate]:
        if self.yolo_detector.available:
            try:
                candidates = self.yolo_detector.detect(image)
                warnings.append("disc_detector_yolo")
                return candidates
            except Exception as exc:  # noqa: BLE001
                warnings.append(f"disc_detector_yolo_failed_using_hough_fallback:{type(exc).__name__}")
        else:
            warnings.append("disc_detector_model_missing_using_hough_fallback")
        return self.hough_detector.detect(image)

    def _decode_image(self, image_bytes: bytes) -> np.ndarray:
        data = np.frombuffer(image_bytes, dtype=np.uint8)
        image = cv2.imdecode(data, cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError("invalid_image")
        return image

    def _resize_for_detection(self, image: np.ndarray) -> tuple[np.ndarray, float]:
        max_side = int(self.config["count"]["max_image_side"])
        height, width = image.shape[:2]
        current_max = max(height, width)
        if current_max <= max_side:
            return image, 1.0

        scale = max_side / float(current_max)
        resized = cv2.resize(image, (int(width * scale), int(height * scale)), interpolation=cv2.INTER_AREA)
        return resized, scale

    def _deduplicate(self, candidates: list[DiscCandidate]) -> list[DiscCandidate]:
        kept: list[DiscCandidate] = []
        distance_ratio = float(self.config["count"]["nms_distance_ratio"])
        for candidate in sorted(candidates, key=lambda item: item.confidence, reverse=True):
            duplicate = False
            for existing in kept:
                distance = ((candidate.x - existing.x) ** 2 + (candidate.y - existing.y) ** 2) ** 0.5
                if distance < min(candidate.r, existing.r) * distance_ratio:
                    duplicate = True
                    break
            if not duplicate:
                kept.append(candidate)
        return kept

    def _gate(self, candidates: list[DiscCandidate], shape: tuple[int, int]) -> tuple[list[DiscCandidate], list[DiscCandidate]]:
        height, width = shape
        confirmed_threshold = float(self.config["count"]["confirmed_confidence"])
        review_threshold = float(self.config["count"]["review_confidence"])

        confirmed = []
        review = []
        radii = [candidate.r for candidate in candidates]
        median_radius = float(np.median(radii)) if radii else 0.0

        for candidate in candidates:
            touches_edge = (
                candidate.x - candidate.r <= 1
                or candidate.y - candidate.r <= 1
                or candidate.x + candidate.r >= width - 1
                or candidate.y + candidate.r >= height - 1
            )
            odd_size = bool(median_radius and (candidate.r < median_radius * 0.55 or candidate.r > median_radius * 1.8))
            review_reasons = []
            if touches_edge:
                review_reasons.append("edge")
            if odd_size:
                review_reasons.append("odd_size")
            if candidate.confidence < confirmed_threshold:
                review_reasons.append("low_confidence")

            if candidate.confidence >= confirmed_threshold and not review_reasons:
                confirmed.append(candidate)
            elif candidate.confidence >= review_threshold:
                review.append(
                    DiscCandidate(
                        candidate.x,
                        candidate.y,
                        candidate.r,
                        candidate.confidence,
                        source=candidate.source,
                        review_reason=",".join(review_reasons) or "review",
                    )
                )

        return confirmed, review

    def _restore_scale(self, candidates: list[DiscCandidate], scale: float) -> list[DiscCandidate]:
        if scale == 1.0:
            return candidates
        return [
            DiscCandidate(
                x=candidate.x / scale,
                y=candidate.y / scale,
                r=candidate.r / scale,
                confidence=candidate.confidence,
                source=candidate.source,
                review_reason=candidate.review_reason,
            )
            for candidate in candidates
        ]
