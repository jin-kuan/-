from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from sample_plate_engine.classifiers.defect_features import FEATURE_NAMES, extract_defect_features, iter_labeled_crops


DEFAULT_DATA_DIR = Path("C:/Users/chuji/Desktop/\u6a23\u54c1\u76e4/ai/dataNew1/training")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train the sample plate defect SVM.")
    parser.add_argument("--data-dir", default=str(DEFAULT_DATA_DIR), help="Folder containing good/ and bad/ crop folders.")
    parser.add_argument("--model-path", default="trained_models/defect_svm.xml", help="Output SVM XML path.")
    parser.add_argument("--report-dir", default="quality_evaluation/defect_training", help="Folder for metrics and CSV output.")
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--c", type=float, default=2.0)
    parser.add_argument("--gamma", type=float, default=1.5)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    data_dir = Path(args.data_dir)
    model_path = Path(args.model_path)
    report_dir = Path(args.report_dir) / datetime.now().strftime("%Y%m%d-%H%M%S")
    report_dir.mkdir(parents=True, exist_ok=True)

    X, y, names = load_dataset(data_dir)
    if X.size == 0:
        raise RuntimeError(f"no_training_images_found:{data_dir}")
    if int((y == 1).sum()) < 2:
        raise RuntimeError("need_at_least_two_bad_samples")

    metrics, rows = cross_validate(X, y, names, args.folds, args.c, args.gamma)
    svm = train_svm(X, y, args.c, args.gamma)
    model_path.parent.mkdir(parents=True, exist_ok=True)
    svm.save(str(model_path))

    metrics.update(
        {
            "data_dir": str(data_dir),
            "model_path": str(model_path),
            "feature_names": FEATURE_NAMES,
            "samples": int(len(y)),
            "good_samples": int((y == 0).sum()),
            "bad_samples": int((y == 1).sum()),
            "svm_c": args.c,
            "svm_gamma": args.gamma,
        }
    )
    write_reports(report_dir, metrics, rows)

    print(f"model: {model_path}")
    print(f"report: {report_dir}")
    print(
        "cv: "
        f"TP={metrics['tp']} FN={metrics['fn']} FP={metrics['fp']} TN={metrics['tn']} "
        f"bad_recall={metrics['bad_recall']:.3f} bad_precision={metrics['bad_precision']:.3f} "
        f"good_specificity={metrics['good_specificity']:.3f} accuracy={metrics['accuracy']:.3f}"
    )


def load_dataset(data_dir: Path) -> tuple[np.ndarray, np.ndarray, list[str]]:
    features: list[np.ndarray] = []
    labels: list[int] = []
    names: list[str] = []
    for path, label in iter_labeled_crops(data_dir):
        image = cv2.imread(str(path))
        if image is None:
            continue
        features.append(extract_defect_features(image))
        labels.append(label)
        names.append(path.name)
    return np.vstack(features).astype(np.float32), np.array(labels, dtype=np.int32), names


def train_svm(X: np.ndarray, y: np.ndarray, c_value: float, gamma: float):
    train_x, train_y = oversample_bad(X, y)
    svm = cv2.ml.SVM_create()
    svm.setType(cv2.ml.SVM_C_SVC)
    svm.setKernel(cv2.ml.SVM_RBF)
    svm.setC(float(c_value))
    svm.setGamma(float(gamma))
    svm.setTermCriteria((cv2.TERM_CRITERIA_MAX_ITER + cv2.TERM_CRITERIA_EPS, 5000, 1e-6))
    svm.train(train_x, cv2.ml.ROW_SAMPLE, train_y)
    return svm


def oversample_bad(X: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    bad_idx = np.where(y == 1)[0]
    good_idx = np.where(y == 0)[0]
    if len(bad_idx) == 0 or len(good_idx) <= len(bad_idx):
        return X, y
    repeat = int(np.ceil(len(good_idx) / len(bad_idx)))
    return np.vstack([X, np.tile(X[bad_idx], (repeat, 1))]), np.concatenate([y, np.tile(y[bad_idx], repeat)])


def cross_validate(
    X: np.ndarray,
    y: np.ndarray,
    names: list[str],
    folds: int,
    c_value: float,
    gamma: float,
) -> tuple[dict, list[dict]]:
    rng = np.random.default_rng(42)
    good_idx = np.where(y == 0)[0]
    bad_idx = np.where(y == 1)[0]
    rng.shuffle(good_idx)
    rng.shuffle(bad_idx)

    folds = max(2, min(int(folds), len(bad_idx), len(good_idx)))
    good_folds = np.array_split(good_idx, folds)
    bad_folds = np.array_split(bad_idx, folds)

    rows: list[dict] = []
    for fold in range(folds):
        test_idx = np.concatenate([good_folds[fold], bad_folds[fold]])
        train_idx = np.setdiff1d(np.arange(len(y)), test_idx)
        svm = train_svm(X[train_idx], y[train_idx], c_value, gamma)
        _, pred = svm.predict(X[test_idx])
        pred = pred.flatten().astype(np.int32)
        for idx, predicted in zip(test_idx, pred):
            rows.append(
                {
                    "fold": fold + 1,
                    "file": names[int(idx)],
                    "expected": int(y[int(idx)]),
                    "predicted": int(predicted),
                    "status": "ok" if int(predicted) == int(y[int(idx)]) else "error",
                }
            )

    return summarize(rows), rows


def summarize(rows: list[dict]) -> dict:
    tp = sum(1 for row in rows if row["expected"] == 1 and row["predicted"] == 1)
    fn = sum(1 for row in rows if row["expected"] == 1 and row["predicted"] == 0)
    fp = sum(1 for row in rows if row["expected"] == 0 and row["predicted"] == 1)
    tn = sum(1 for row in rows if row["expected"] == 0 and row["predicted"] == 0)
    total = max(len(rows), 1)
    return {
        "tp": tp,
        "fn": fn,
        "fp": fp,
        "tn": tn,
        "bad_recall": tp / max(tp + fn, 1),
        "bad_precision": tp / max(tp + fp, 1),
        "good_specificity": tn / max(tn + fp, 1),
        "accuracy": (tp + tn) / total,
    }


def write_reports(report_dir: Path, metrics: dict, rows: list[dict]) -> None:
    with (report_dir / "metrics.json").open("w", encoding="utf-8") as f:
        json.dump(metrics, f, ensure_ascii=False, indent=2)
    with (report_dir / "cross_validation.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=["fold", "file", "expected", "predicted", "status"])
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
