from __future__ import annotations

import argparse
import csv
import sys
from datetime import datetime
from pathlib import Path

import cv2

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from sample_plate_engine.managers.model_manager import ModelManager
from sample_plate_engine.pipeline.count_pipeline import CountPipeline
from sample_plate_engine.pipeline.defect_pipeline import DefectPipeline
from sample_plate_web.config import load_config


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run sample plate benchmark without starting Flask.")
    parser.add_argument("--source-dir", required=True, help="Directory containing test images.")
    parser.add_argument("--output-dir", default="quality_evaluation/results", help="Directory for CSV and marked images.")
    parser.add_argument("--limit", type=int, default=30, help="Maximum number of images to run.")
    parser.add_argument("--mode", choices=["count", "detect", "both"], default="both")
    parser.add_argument("--cases-csv", help="CSV with image_path and expected_total columns.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    source_dir = Path(args.source_dir)
    if not source_dir.exists():
        raise FileNotFoundError(source_dir)

    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir = Path(args.output_dir) / timestamp
    marked_dir = run_dir / "marked"
    marked_dir.mkdir(parents=True, exist_ok=True)

    config = load_config()
    model_manager = ModelManager(config)
    count_pipeline = CountPipeline(config, model_manager)
    defect_pipeline = DefectPipeline(config, model_manager, count_pipeline)

    expected_by_path = _load_cases(Path(args.cases_csv)) if args.cases_csv else {}
    if expected_by_path:
        images = [Path(path) for path in expected_by_path.keys() if Path(path).exists()]
    else:
        images = [
            path
            for path in sorted(source_dir.rglob("*"))
            if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
        ]
    images = images[: max(1, args.limit)]

    csv_path = run_dir / "results.csv"
    fieldnames = [
        "image_path",
        "mode",
        "status",
        "confirmed_count",
        "review_count",
        "good",
        "bad",
        "suspect",
        "processing_time_ms",
                "warnings",
                "review_reasons",
                "expected_total",
                "count_error",
                "over_count",
                "under_count",
                "marked_path",
                "error",
    ]
    rows = []
    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for index, image_path in enumerate(images, start=1):
            print(f"[{index}/{len(images)}] {image_path.name}", flush=True)
            image_bytes = image_path.read_bytes()
            modes = ["count", "detect"] if args.mode == "both" else [args.mode]
            for mode in modes:
                row = _run_one(
                    mode,
                    image_path,
                    image_bytes,
                    marked_dir,
                    count_pipeline,
                    defect_pipeline,
                    expected_by_path.get(str(image_path.resolve())),
                )
                rows.append(row)
                writer.writerow(row)
                f.flush()

    ok_rows = [row for row in rows if row["status"] == "ok"]
    error_rows = [row for row in rows if row["status"] != "ok"]
    avg_ms = int(sum(int(row["processing_time_ms"]) for row in ok_rows) / len(ok_rows)) if ok_rows else 0
    count_rows = [row for row in ok_rows if row["mode"] == "count" and row["count_error"] != ""]
    over_rows = [row for row in count_rows if int(row["over_count"]) > 0]
    under_rows = [row for row in count_rows if int(row["under_count"]) > 0]
    print()
    print(f"Results: {csv_path}")
    print(f"Marked images: {marked_dir}")
    print(f"Rows: {len(rows)}, ok: {len(ok_rows)}, errors: {len(error_rows)}, avg_ms: {avg_ms}")
    if count_rows:
        mean_abs_error = sum(abs(int(row["count_error"])) for row in count_rows) / len(count_rows)
        print(f"Count MAE: {mean_abs_error:.2f}, over rows: {len(over_rows)}, under rows: {len(under_rows)}")


def _load_cases(cases_csv: Path) -> dict[str, int]:
    expected_by_path: dict[str, int] = {}
    with cases_csv.open("r", newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            image_path = row.get("image_path", "").strip()
            expected_total = row.get("expected_total", "").strip()
            if not image_path or not expected_total:
                continue
            expected_by_path[str(Path(image_path).resolve())] = int(expected_total)
    return expected_by_path


def _run_one(
    mode: str,
    image_path: Path,
    image_bytes: bytes,
    marked_dir: Path,
    count_pipeline: CountPipeline,
    defect_pipeline: DefectPipeline,
    expected_total: int | None = None,
) -> dict:
    try:
        result = count_pipeline.run(image_bytes) if mode == "count" else defect_pipeline.run(image_bytes)
        marked_image = result.pop("marked_image")
        marked_path = marked_dir / f"{image_path.stem}_{mode}.jpg"
        cv2.imwrite(str(marked_path), marked_image)
        confirmed_count = int(result.get("confirmed_count", 0))
        count_error = confirmed_count - expected_total if expected_total is not None else ""
        review_reasons = sorted(
            {
                reason
                for item in result.get("detections", {}).get("review", [])
                for reason in str(item.get("review_reason", "")).split(",")
                if reason
            }
        )
        return {
            "image_path": str(image_path),
            "mode": mode,
            "status": "ok",
            "confirmed_count": confirmed_count,
            "review_count": result.get("review_count", ""),
            "good": result.get("good", ""),
            "bad": result.get("bad", ""),
            "suspect": result.get("suspect", ""),
            "processing_time_ms": result.get("processing_time_ms", 0),
            "warnings": " | ".join(result.get("warnings", [])),
            "review_reasons": " | ".join(review_reasons),
            "expected_total": expected_total if expected_total is not None else "",
            "count_error": count_error,
            "over_count": max(count_error, 0) if expected_total is not None else "",
            "under_count": max(-count_error, 0) if expected_total is not None else "",
            "marked_path": str(marked_path),
            "error": "",
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "image_path": str(image_path),
            "mode": mode,
            "status": "error",
            "confirmed_count": "",
            "review_count": "",
            "good": "",
            "bad": "",
            "suspect": "",
            "processing_time_ms": 0,
            "warnings": "",
            "review_reasons": "",
            "expected_total": expected_total if expected_total is not None else "",
            "count_error": "",
            "over_count": "",
            "under_count": "",
            "marked_path": "",
            "error": f"{type(exc).__name__}: {exc}",
        }


if __name__ == "__main__":
    main()
