from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from sample_plate_engine.detectors.hough_fallback import DiscCandidate


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

FEATURE_NAMES = [
    "area_ratio",
    "circularity",
    "solidity",
    "extent",
    "radius_ratio",
    "center_offset",
    "mask_fill",
    "gray_mean",
    "gray_std",
    "lap_mean",
    "edge_density",
    "dark_ratio",
    "bright_ratio",
    "sat_mean",
    "hue_yellow_bg",
]


def crop_candidate(image: np.ndarray, candidate: DiscCandidate, padding: float = 1.08) -> np.ndarray:
    height, width = image.shape[:2]
    radius = max(float(candidate.r), 3.0)
    half = max(8, int(round(radius * padding)))
    cx = int(round(candidate.x))
    cy = int(round(candidate.y))

    x1 = max(0, cx - half)
    y1 = max(0, cy - half)
    x2 = min(width, cx + half)
    y2 = min(height, cy + half)
    crop = image[y1:y2, x1:x2]
    return crop if crop.size else image


def extract_defect_features(image: np.ndarray) -> np.ndarray:
    if image.ndim != 3:
        raise ValueError("expected_bgr_image")

    height, width = image.shape[:2]
    mask, contour = _disc_mask(image)
    px = mask > 0
    if not np.any(px):
        mask = _center_circle_mask(height, width)
        px = mask > 0
        contour = _mask_contour(mask)

    contour_area = max(float(cv2.contourArea(contour)), 1.0)
    perimeter = max(float(cv2.arcLength(contour, True)), 1.0)
    hull = cv2.convexHull(contour)
    hull_area = max(float(cv2.contourArea(hull)), 1.0)
    x, y, box_w, box_h = cv2.boundingRect(contour)

    moments = cv2.moments(contour)
    if moments["m00"]:
        center_x = moments["m10"] / moments["m00"]
        center_y = moments["m01"] / moments["m00"]
    else:
        center_x = x + box_w / 2.0
        center_y = y + box_h / 2.0

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY).astype(np.float32)
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    lap = np.abs(cv2.Laplacian(gray, cv2.CV_32F))
    edges = cv2.Canny(gray.astype(np.uint8), 60, 140)
    gray_px = gray[px]

    mean_gray = float(gray_px.mean()) if gray_px.size else 128.0
    std_gray = float(gray_px.std()) if gray_px.size else 0.0
    dark_cut = max(mean_gray - std_gray, 50.0)
    bright_cut = min(mean_gray + std_gray, 230.0)
    bg = ~px
    hue = hsv[:, :, 0]

    enclosing_area = np.pi * (max(box_w, box_h) / 2.0) ** 2
    features = np.array(
        [
            float(px.sum()) / max(float(height * width), 1.0),
            4.0 * np.pi * contour_area / (perimeter * perimeter),
            contour_area / hull_area,
            contour_area / max(float(box_w * box_h), 1.0),
            (max(box_w, box_h) / 2.0) / max(min(width, height) / 2.0, 1.0),
            (((center_x - width / 2.0) ** 2 + (center_y - height / 2.0) ** 2) ** 0.5) / max(min(width, height), 1),
            float(px.sum()) / max(enclosing_area, 1.0),
            mean_gray / 255.0,
            std_gray / 128.0,
            (float(lap[px].mean()) if np.any(px) else float(lap.mean())) / 64.0,
            float((edges[px] > 0).mean()) if np.any(px) else float((edges > 0).mean()),
            float((gray_px < dark_cut).mean()) if gray_px.size else 0.0,
            float((gray_px > bright_cut).mean()) if gray_px.size else 0.0,
            (float(hsv[:, :, 1][px].mean()) if np.any(px) else float(hsv[:, :, 1].mean())) / 255.0,
            float(((hue[bg] >= 8) & (hue[bg] <= 50) & (hsv[:, :, 1][bg] >= 35) & (hsv[:, :, 2][bg] >= 35)).mean())
            if np.any(bg)
            else 0.0,
        ],
        dtype=np.float32,
    )
    return features


def iter_labeled_crops(data_dir: Path) -> list[tuple[Path, int]]:
    rows: list[tuple[Path, int]] = []
    for label_name, label in (("good", 0), ("bad", 1)):
        folder = data_dir / label_name
        if not folder.exists():
            continue
        for path in sorted(folder.iterdir()):
            if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:
                rows.append((path, label))
    return rows


def _disc_mask(image: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    height, width = image.shape[:2]
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    yellow = cv2.inRange(hsv, np.array([8, 35, 35]), np.array([50, 255, 255]))
    obj = cv2.bitwise_not(yellow)

    k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    k5 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    obj = cv2.morphologyEx(obj, cv2.MORPH_OPEN, k3, iterations=1)
    obj = cv2.morphologyEx(obj, cv2.MORPH_CLOSE, k5, iterations=2)

    contours, _ = cv2.findContours(obj, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        mask = _center_circle_mask(height, width)
        return mask, _mask_contour(mask)

    center_x = width / 2.0
    center_y = height / 2.0

    def score(contour: np.ndarray) -> float:
        area = float(cv2.contourArea(contour))
        moments = cv2.moments(contour)
        if moments["m00"]:
            cx = moments["m10"] / moments["m00"]
            cy = moments["m01"] / moments["m00"]
        else:
            x, y, box_w, box_h = cv2.boundingRect(contour)
            cx = x + box_w / 2.0
            cy = y + box_h / 2.0
        offset = ((cx - center_x) ** 2 + (cy - center_y) ** 2) ** 0.5
        return area - offset * 2.0

    contour = max(contours, key=score)
    mask = np.zeros((height, width), dtype=np.uint8)
    cv2.drawContours(mask, [contour], -1, 255, -1)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, k5, iterations=1)
    return mask, _mask_contour(mask)


def _center_circle_mask(height: int, width: int) -> np.ndarray:
    mask = np.zeros((height, width), dtype=np.uint8)
    cv2.circle(mask, (width // 2, height // 2), max(3, int(min(width, height) * 0.46)), 255, -1)
    return mask


def _mask_contour(mask: np.ndarray) -> np.ndarray:
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        raise ValueError("empty_disc_mask")
    return max(contours, key=cv2.contourArea)
