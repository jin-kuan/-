from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from sample_plate_engine.managers.record_manager import RecordManager


TAIPEI_TZ = timezone(timedelta(hours=8))


class FeedbackManager:
    def __init__(self, record_manager: RecordManager) -> None:
        self.record_manager = record_manager

    def flag_record(self, record_id: str, feedback: dict) -> dict:
        record_dir = self.record_manager.move_to_flagged(record_id)
        feedback_payload = {
            "record_id": record_id,
            "timestamp": datetime.now(TAIPEI_TZ).isoformat(),
            "correct_count": feedback.get("correct_count"),
            "problem_type": feedback.get("problem_type"),
            "note": feedback.get("note", ""),
        }
        (record_dir / "feedback.json").write_text(
            json.dumps(feedback_payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        result_path = record_dir / "result.json"
        result = json.loads(result_path.read_text(encoding="utf-8"))
        result["flagged"] = True
        result["feedback"] = feedback_payload
        result["original_url"] = "/records/" + (record_dir / "original.jpg").relative_to(self.record_manager.root).as_posix()
        result["marked_url"] = "/records/" + (record_dir / "marked.jpg").relative_to(self.record_manager.root).as_posix()
        result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        return result
