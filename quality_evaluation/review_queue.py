from __future__ import annotations

import argparse
import csv
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build a human review queue from benchmark results.")
    parser.add_argument("--results-csv", required=True)
    parser.add_argument("--output-csv", default="quality_evaluation/review_queue.csv")
    parser.add_argument("--min-review", type=int, default=1)
    parser.add_argument("--min-confirmed", type=int, default=100)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    rows = []
    with Path(args.results_csv).open("r", newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if row.get("status") != "ok" or row.get("mode") != "count":
                continue
            review_count = int(row.get("review_count") or 0)
            confirmed_count = int(row.get("confirmed_count") or 0)
            if review_count >= args.min_review or confirmed_count >= args.min_confirmed:
                note = "review candidates present" if review_count >= args.min_review else "high count dense scene"
                rows.append(
                    {
                        "image_path": row["image_path"],
                        "pred_confirmed": row["confirmed_count"],
                        "pred_review": row["review_count"],
                        "expected_total": "",
                        "confirmed": "no",
                        "notes": note,
                        "review_reasons": row.get("review_reasons", ""),
                        "marked_path": row["marked_path"],
                    }
                )

    output = Path(args.output_csv)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "image_path",
                "pred_confirmed",
                "pred_review",
                "expected_total",
                "confirmed",
                "notes",
                "review_reasons",
                "marked_path",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)
    print(f"Review queue: {output}")
    print(f"Rows: {len(rows)}")


if __name__ == "__main__":
    main()
