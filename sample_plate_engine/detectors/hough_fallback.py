from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True)
class DiscCandidate:
    x: float
    y: float
    r: float
    confidence: float
    source: str = "hough"
    review_reason: str = ""

    def to_dict(self) -> dict:
        data = {
            "x": round(self.x, 2),
            "y": round(self.y, 2),
            "r": round(self.r, 2),
            "confidence": round(self.confidence, 3),
            "source": self.source,
        }
        if self.review_reason:
            data["review_reason"] = self.review_reason
        return data


class HoughFallbackDetector:
    def detect(self, image: np.ndarray) -> list[DiscCandidate]:
        height, width = image.shape[:2]
        short_side = min(height, width)

        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        gray = cv2.equalizeHist(gray)
        blurred = cv2.medianBlur(gray, 5)

        min_radius = max(8, int(short_side * 0.012))
        max_radius = max(min_radius + 4, int(short_side * 0.08))
        min_dist = max(10, int(min_radius * 1.45))

        circles = cv2.HoughCircles(
            blurred,
            cv2.HOUGH_GRADIENT,
            dp=1.2,
            minDist=min_dist,
            param1=90,
            param2=24,
            minRadius=min_radius,
            maxRadius=max_radius,
        )
        if circles is None:
            return []

        raw = np.round(circles[0, :]).astype("float32")
        candidates = [self._score_circle(gray, x, y, r) for x, y, r in raw]
        return [candidate for candidate in candidates if candidate.confidence >= 0.2]

    def _score_circle(self, gray: np.ndarray, x: float, y: float, r: float) -> DiscCandidate:
        height, width = gray.shape[:2]
        mask = np.zeros_like(gray, dtype=np.uint8)
        cv2.circle(mask, (int(x), int(y)), int(max(2, r)), 255, 2)

        edges = cv2.Canny(gray, 60, 140)
        edge_pixels = cv2.countNonZero(cv2.bitwise_and(edges, edges, mask=mask))
        circumference = max(1.0, 2.0 * np.pi * r)
        edge_score = min(1.0, edge_pixels / circumference)

        x1 = max(0, int(x - r))
        y1 = max(0, int(y - r))
        x2 = min(width, int(x + r))
        y2 = min(height, int(y + r))
        crop = gray[y1:y2, x1:x2]
        contrast_score = 0.0 if crop.size == 0 else min(1.0, float(crop.std()) / 45.0)

        confidence = (edge_score * 0.7) + (contrast_score * 0.3)
        return DiscCandidate(float(x), float(y), float(r), float(confidence))
