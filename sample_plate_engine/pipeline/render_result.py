from __future__ import annotations

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from sample_plate_engine.detectors.hough_fallback import DiscCandidate


GREEN = (46, 160, 67)
ORANGE = (0, 145, 255)
RED = (40, 40, 220)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
LINE_THICKNESS = 2
LABEL_THICKNESS = 2
CENTER_RADIUS = 2
LABEL_SCALE = 0.52


def render_count_result(
    image: np.ndarray,
    confirmed: list[DiscCandidate],
    review: list[DiscCandidate],
    warnings: list[str],
) -> np.ndarray:
    for index, candidate in enumerate(confirmed, start=1):
        _draw_disc(image, candidate, GREEN, str(index))

    for index, candidate in enumerate(review, start=1):
        _draw_disc(image, candidate, ORANGE, str(index))

    overlay = image.copy()
    cv2.rectangle(overlay, (0, 0), (min(image.shape[1], 620), 76), BLACK, -1)
    cv2.addWeighted(overlay, 0.55, image, 0.45, 0, image)
    _put_chinese_text(image, f"正式：{len(confirmed)}", (16, 16), WHITE, 22)
    _put_chinese_text(image, f"待確認：{len(review)}", (16, 46), ORANGE, 22)
    if review or _needs_manual_check(warnings):
        _put_chinese_text(image, "請人工複查", (220, 31), RED, 22)
    return image


def render_defect_labels(image: np.ndarray, confirmed: list[dict], review: list[dict]) -> np.ndarray:
    _put_chinese_text(image, f"好品：{len(confirmed)}", (16, 128), GREEN, 20)
    _put_chinese_text(image, f"疑似：{len(review)}", (16, 156), ORANGE, 20)
    return image


def render_defect_result(
    image: np.ndarray,
    good: list[DiscCandidate],
    bad: list[DiscCandidate],
    suspect: list[DiscCandidate],
    warnings: list[str],
) -> np.ndarray:
    for index, candidate in enumerate(good, start=1):
        _draw_disc(image, candidate, GREEN, str(index))
    for index, candidate in enumerate(bad, start=1):
        _draw_disc(image, candidate, RED, str(index))
        center = (int(candidate.x), int(candidate.y))
        d = max(int(candidate.r * 0.45), 5)
        cv2.line(image, (center[0] - d, center[1] - d), (center[0] + d, center[1] + d), RED, LINE_THICKNESS)
        cv2.line(image, (center[0] + d, center[1] - d), (center[0] - d, center[1] + d), RED, LINE_THICKNESS)
    for index, candidate in enumerate(suspect, start=1):
        _draw_disc(image, candidate, ORANGE, str(index))

    overlay = image.copy()
    cv2.rectangle(overlay, (0, 0), (min(image.shape[1], 680), 104), BLACK, -1)
    cv2.addWeighted(overlay, 0.55, image, 0.45, 0, image)
    _put_chinese_text(image, f"好品：{len(good)}", (16, 12), GREEN, 21)
    _put_chinese_text(image, f"瑕疵：{len(bad)}", (16, 42), RED, 21)
    _put_chinese_text(image, f"疑似：{len(suspect)}", (16, 72), ORANGE, 21)
    if suspect or _needs_manual_check(warnings):
        _put_chinese_text(image, "請人工複查", (220, 42), RED, 21)
    return image


def _draw_disc(image: np.ndarray, candidate: DiscCandidate, color: tuple[int, int, int], label: str) -> None:
    center = (int(candidate.x), int(candidate.y))
    radius = int(candidate.r)
    cv2.circle(image, center, radius, color, LINE_THICKNESS, lineType=cv2.LINE_AA)
    cv2.circle(image, center, CENTER_RADIUS, color, -1)

    (text_w, text_h), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, LABEL_SCALE, LABEL_THICKNESS)
    label_origin = (center[0] - text_w // 2, center[1] + text_h // 2)
    cv2.putText(image, label, label_origin, cv2.FONT_HERSHEY_SIMPLEX, LABEL_SCALE, color, LABEL_THICKNESS, lineType=cv2.LINE_AA)


def _put_chinese_text(
    image: np.ndarray,
    text: str,
    origin: tuple[int, int],
    color: tuple[int, int, int],
    size: int,
) -> None:
    pil_image = Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
    draw = ImageDraw.Draw(pil_image)
    draw.text(origin, text, font=_font(size), fill=(color[2], color[1], color[0]))
    image[:] = cv2.cvtColor(np.array(pil_image), cv2.COLOR_RGB2BGR)


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/msjh.ttc",
        "C:/Windows/Fonts/msjhbd.ttc",
        "C:/Windows/Fonts/mingliu.ttc",
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _needs_manual_check(warnings: list[str]) -> bool:
    informational = {
        "disc_detector_yolo",
        "defect_classifier_svm",
        "defect_classifier_skipped_non_yellow_scene",
    }
    return any(warning not in informational for warning in warnings)
