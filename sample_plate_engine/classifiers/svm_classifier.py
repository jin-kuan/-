from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from sample_plate_engine.classifiers.defect_features import FEATURE_NAMES, crop_candidate, extract_defect_features
from sample_plate_engine.detectors.hough_fallback import DiscCandidate


YELLOW_BG_FEATURE_INDEX = FEATURE_NAMES.index("hue_yellow_bg")
MIN_YELLOW_BG_RATIO = 0.60


class SvmDefectClassifier:
    def __init__(self, model_path: Path) -> None:
        self.model_path = model_path
        self._svm = None

    @property
    def available(self) -> bool:
        return self.model_path.exists()

    def classify(self, image: np.ndarray, candidates: list[DiscCandidate]) -> tuple[list[DiscCandidate], list[DiscCandidate]]:
        svm = self._get_model()
        var_count = int(svm.getVarCount())
        if var_count != len(FEATURE_NAMES):
            raise ValueError(f"defect_model_feature_count_mismatch:{var_count}!={len(FEATURE_NAMES)}")

        good: list[DiscCandidate] = []
        bad: list[DiscCandidate] = []

        for candidate in candidates:
            crop = crop_candidate(image, candidate)
            feat = extract_defect_features(crop).reshape(1, -1).astype(np.float32)
            if float(feat[0, YELLOW_BG_FEATURE_INDEX]) < MIN_YELLOW_BG_RATIO:
                good.append(candidate)
                continue
            _, pred = svm.predict(feat)
            if int(pred[0, 0]) == 1:
                bad.append(candidate)
            else:
                good.append(candidate)
        return good, bad

    def _get_model(self):
        if self._svm is None:
            if not self.available:
                raise FileNotFoundError(self.model_path)
            self._svm = cv2.ml.SVM.load(str(self.model_path))
        return self._svm
