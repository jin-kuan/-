from __future__ import annotations

import json
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import cv2
import numpy as np


TAIPEI_TZ = timezone(timedelta(hours=8))


class RecordManager:
    def __init__(self, root: Path, retention_days: int) -> None:
        self.root = root
        self.retention_days = retention_days
        self.normal_root = self.root / "normal"
        self.flagged_root = self.root / "flagged"
        self.normal_root.mkdir(parents=True, exist_ok=True)
        self.flagged_root.mkdir(parents=True, exist_ok=True)

    def save_result(self, original_bytes: bytes, marked_image: np.ndarray, result: dict) -> dict:
        now = datetime.now(TAIPEI_TZ)
        record_id = f"{now.strftime('%Y%m%d-%H%M%S')}-{uuid4().hex[:8]}"
        record_dir = self.normal_root / now.strftime("%Y-%m-%d") / record_id
        record_dir.mkdir(parents=True, exist_ok=True)

        original_path = record_dir / "original.jpg"
        marked_path = record_dir / "marked.jpg"
        result_path = record_dir / "result.json"

        original_path.write_bytes(original_bytes)
        cv2.imwrite(str(marked_path), marked_image)

        result.update(
            {
                "record_id": record_id,
                "timestamp": now.isoformat(),
                "flagged": False,
                "original_url": self._url_for(original_path),
                "marked_url": self._url_for(marked_path),
            }
        )
        result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        return result

    def recent(self, limit: int = 20) -> list[dict]:
        records = []
        for result_path in self.root.glob("*/*/*/result.json"):
            try:
                records.append(json.loads(result_path.read_text(encoding="utf-8")))
            except (OSError, json.JSONDecodeError):
                continue
        records.sort(key=lambda item: item.get("timestamp", ""), reverse=True)
        return records[: max(1, min(limit, 100))]

    def find_record_dir(self, record_id: str) -> Path:
        matches = list(self.root.glob(f"*/*/{record_id}"))
        if not matches:
            raise FileNotFoundError(record_id)
        return matches[0]

    def move_to_flagged(self, record_id: str) -> Path:
        source = self.find_record_dir(record_id)
        if source.parts[-3] == "flagged":
            return source

        date_part = source.parent.name
        target = self.flagged_root / date_part / record_id
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            shutil.rmtree(target)
        shutil.move(str(source), str(target))
        return target

    def cleanup_normal_records(self) -> None:
        cutoff = datetime.now(TAIPEI_TZ) - timedelta(days=self.retention_days)
        for day_dir in self.normal_root.iterdir():
            if not day_dir.is_dir():
                continue
            try:
                day = datetime.strptime(day_dir.name, "%Y-%m-%d").replace(tzinfo=TAIPEI_TZ)
            except ValueError:
                continue
            if day < cutoff:
                shutil.rmtree(day_dir, ignore_errors=True)

    def _url_for(self, path: Path) -> str:
        return "/records/" + path.relative_to(self.root).as_posix()
