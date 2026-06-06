from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from sample_plate_engine.classifiers.defect_features import FEATURE_NAMES, extract_defect_features, iter_labeled_crops


DEFAULT_DATA_DIR = Path("C:/Users/chuji/Desktop/\u6a23\u54c1\u76e4/ai/dataNew1/training")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate the defect SVM on labeled crop folders.")
    parser.add_argument("--data-dir", default=str(DEFAULT_DATA_DIR), help="Folder containing good/ and bad/ crop folders.")
    parser.add_argument("--model-path", default="trained_models/defect_svm.xml")
    parser.add_argument("--output-dir", default="quality_evaluation/defect_eval")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    data_dir = Path(args.data_dir)
    model_path = Path(args.model_path)
    output_dir = Path(args.output_dir) / datetime.now().strftime("%Y%m%d-%H%M%S")
    output_dir.mkdir(parents=True, exist_ok=True)

    svm = cv2.ml.SVM.load(str(model_path))
    expected_features = int(svm.getVarCount())
    if expected_features != len(FEATURE_NAMES):
        raise RuntimeError(f"feature_count_mismatch:{expected_features}!={len(FEATURE_NAMES)}")

    rows = []
    for path, expected in iter_labeled_crops(data_dir):
        image = cv2.imread(str(path))
        if image is None:
            continue
        feature = extract_defect_features(image).reshape(1, -1).astype(np.float32)
        _, pred = svm.predict(feature)
        predicted = int(pred[0, 0])
        rows.append(
            {
                "file": str(path),
                "expected": expected,
                "predicted": predicted,
                "status": "ok" if predicted == expected else "error",
            }
        )

    metrics = summarize(rows)
    metrics.update(
        {
            "data_dir": str(data_dir),
            "model_path": str(model_path),
            "feature_names": FEATURE_NAMES,
            "samples": len(rows),
        }
    )

    with (output_dir / "metrics.json").open("w", encoding="utf-8") as f:
        json.dump(metrics, f, ensure_ascii=False, indent=2)
    with (output_dir / "results.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=["file", "expected", "predicted", "status"])
        writer.writeheader()
        writer.writerows(rows)

    print(f"results: {output_dir}")
    print(
        f"TP={metrics['tp']} FN={metrics['fn']} FP={metrics['fp']} TN={metrics['tn']} "
        f"bad_recall={metrics['bad_recall']:.3f} bad_precision={metrics['bad_precision']:.3f} "
        f"good_specificity={metrics['good_specificity']:.3f} accuracy={metrics['accuracy']:.3f}"
    )


def summarize(rows: list[dict]) -> dict:
    tp = sum(1 for row in rows if row["expected"] == 1 and row["predicted"] == 1)
    fn = sum(1 for row in rows if row["expected"] == 1 and row["predicted"] == 0)
    fp = sum(1 for row in rows if row["expected"] == 0 and row["predicted"] == 1)
    tn = sum(1 for row in rows if row["expected"] == 0 and row["predicted"] == 0)
    return {
        "tp": tp,
        "fn": fn,
        "fp": fp,
        "tn": tn,
        "bad_recall": tp / max(tp + fn, 1),
        "bad_precision": tp / max(tp + fp, 1),
        "good_specificity": tn / max(tn + fp, 1),
        "accuracy": (tp + tn) / max(len(rows), 1),
    }


if __name__ == "__main__":
    main()
