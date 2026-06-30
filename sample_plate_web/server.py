from __future__ import annotations

import json
import time
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

from sample_plate_web.config import DATA_ROOT, ROOT_DIR, load_config
from sample_plate_web.network import get_lan_ips
from sample_plate_engine.managers.feedback_manager import FeedbackManager
from sample_plate_engine.managers.model_manager import ModelManager
from sample_plate_engine.managers.record_manager import RecordManager
from sample_plate_engine.pipeline.count_pipeline import CountPipeline
from sample_plate_engine.pipeline.defect_pipeline import DefectPipeline


def create_app() -> Flask:
    config = load_config()
    app = Flask(__name__, static_folder=str(ROOT_DIR / "sample_plate_web" / "static"))
    app.config["MAX_CONTENT_LENGTH"] = int(config["max_upload_mb"]) * 1024 * 1024

    model_manager = ModelManager(config)
    record_manager = RecordManager(DATA_ROOT / "records", int(config["records_retention_days"]))
    feedback_manager = FeedbackManager(record_manager)
    count_pipeline = CountPipeline(config, model_manager)
    defect_pipeline = DefectPipeline(config, model_manager, count_pipeline)

    record_manager.cleanup_normal_records()

    @app.get("/")
    def index():
        return send_from_directory(app.static_folder, "index.html")

    @app.get("/static/<path:path>")
    def static_files(path: str):
        return send_from_directory(app.static_folder, path)

    @app.get("/records/<path:path>")
    def record_file(path: str):
        return send_from_directory(DATA_ROOT / "records", path)

    @app.get("/health")
    def health():
        return jsonify({"ok": True, "time": time.time()})

    @app.get("/model_status")
    def model_status():
        return jsonify(model_manager.status())

    @app.get("/records/recent")
    def recent_records():
        limit = request.args.get("limit", default=20, type=int)
        return jsonify({"records": record_manager.recent(limit=limit)})

    @app.post("/count")
    def count():
        image_bytes, error = _read_upload()
        if error:
            return jsonify({"error": error}), 400

        try:
            result = count_pipeline.run(image_bytes)
            saved = record_manager.save_result(
                original_bytes=image_bytes,
                marked_image=result.pop("marked_image"),
                result=result,
            )
            return jsonify(saved)
        except Exception as exc:  # noqa: BLE001
            return jsonify({"error": "count_failed", "detail": str(exc)}), 500

    @app.post("/detect")
    def detect():
        image_bytes, error = _read_upload()
        if error:
            return jsonify({"error": error}), 400

        try:
            result = defect_pipeline.run(image_bytes)
            saved = record_manager.save_result(
                original_bytes=image_bytes,
                marked_image=result.pop("marked_image"),
                result=result,
            )
            return jsonify(saved)
        except Exception as exc:  # noqa: BLE001
            return jsonify({"error": "detect_failed", "detail": str(exc)}), 500

    @app.post("/feedback")
    def feedback():
        payload = request.get_json(silent=True) or {}
        record_id = payload.get("record_id")
        if not record_id:
            return jsonify({"error": "record_id_required"}), 400
        try:
            saved = feedback_manager.flag_record(record_id, payload)
            return jsonify(saved)
        except FileNotFoundError:
            return jsonify({"error": "record_not_found"}), 404
        except Exception as exc:  # noqa: BLE001
            return jsonify({"error": "feedback_failed", "detail": str(exc)}), 500

    return app


def _read_upload() -> tuple[bytes | None, str | None]:
    if "image" not in request.files:
        return None, "image_file_required"

    image_file = request.files["image"]
    image_bytes = image_file.read()
    if not image_bytes:
        return None, "empty_image"
    return image_bytes, None


def main() -> None:
    config = load_config()
    host = config["host"]
    port = int(config["port"])
    lan_urls = [f"http://{ip}:{port}" for ip in get_lan_ips()]

    print("Sample Plate Counter")
    print(f"Local: http://127.0.0.1:{port}")
    for lan_url in lan_urls:
        print(f"LAN:   {lan_url}")
    print("Press Ctrl+C to stop.")

    app = create_app()
    try:
        app.run(host=host, port=port, threaded=True)
    except OSError as exc:
        print(json.dumps({"error": "server_start_failed", "detail": str(exc)}, ensure_ascii=False))
        raise


if __name__ == "__main__":
    main()
