from __future__ import annotations

from datetime import datetime
import logging
import multiprocessing
import os
from pathlib import Path
import socket
import sys
import threading
import time
import traceback
import webbrowser

from sample_plate_web.config import APP_ROOT, DATA_ROOT, load_config
from sample_plate_web.network import get_lan_ips
from sample_plate_web.server import create_app


def main() -> None:
    log_path = _prepare_runtime_environment()
    config = load_config()
    preferred_port = int(config["port"])
    host = str(config.get("host", "0.0.0.0"))
    port = _pick_port(host, preferred_port)
    local_url = f"http://127.0.0.1:{port}/"
    lan_urls = [f"http://{ip}:{port}/" for ip in get_lan_ips()]

    print(f"樣品盤檢測系統 {config['model_version']}")
    if port != preferred_port:
        print(f"注意：{preferred_port} 已被占用，已自動改用 {port}。")
    print(f"本機網址：{local_url}")
    print("手機網址：")
    for url in lan_urls:
        print(f"  {url}")
    print(f"資料紀錄：{DATA_ROOT / 'records'}")
    print(f"啟動紀錄：{log_path}")
    print("手機連不上時，請確認手機與電腦在同一個 Wi-Fi，且 Windows 防火牆允許此程式。")
    print("關閉此視窗即可停止程式。")

    logging.info(
        "application_starting version=%s host=%s port=%s lan_urls=%s app_root=%s data_root=%s",
        config["model_version"],
        host,
        port,
        ",".join(lan_urls),
        APP_ROOT,
        DATA_ROOT,
    )
    if not os.environ.get("SAMPLE_PLATE_NO_BROWSER"):
        threading.Thread(target=_open_browser, args=(local_url,), daemon=True).start()
    app = create_app()
    app.run(host=host, port=port, threaded=True, use_reloader=False)


def run() -> None:
    try:
        main()
    except Exception as exc:  # noqa: BLE001
        log_path = _write_startup_failure(exc)
        print("")
        print("啟動失敗，程式已保留錯誤資訊。")
        print(f"錯誤類型：{type(exc).__name__}")
        print(f"錯誤內容：{exc}")
        print(f"日誌位置：{log_path}")
        print("請把這個日誌檔傳回來，以便判斷客戶電腦的實際原因。")
        _pause_before_exit()
        raise SystemExit(1) from exc


def _prepare_runtime_environment() -> Path:
    runtime_dirs = {
        "YOLO_CONFIG_DIR": DATA_ROOT / ".ultralytics",
        "MPLCONFIGDIR": DATA_ROOT / ".matplotlib",
    }
    for env_name, directory in runtime_dirs.items():
        directory.mkdir(parents=True, exist_ok=True)
        os.environ.setdefault(env_name, str(directory))

    log_dir = DATA_ROOT / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"startup_{datetime.now():%Y%m%d-%H%M%S}.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.FileHandler(log_path, encoding="utf-8")],
        force=True,
    )
    return log_path


def _pick_port(host: str, preferred_port: int, attempts: int = 20) -> int:
    for port in range(preferred_port, preferred_port + attempts + 1):
        if _port_available(host, port):
            return port
    raise RuntimeError(f"找不到可用的連接埠：{preferred_port}-{preferred_port + attempts}")


def _port_available(host: str, port: int) -> bool:
    bind_host = "" if host in {"0.0.0.0", "::"} else host
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((bind_host, port))
        except OSError:
            return False
    return True


def _write_startup_failure(exc: Exception) -> Path:
    try:
        log_dir = DATA_ROOT / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        log_path = log_dir / f"startup_error_{datetime.now():%Y%m%d-%H%M%S}.log"
        details = [
            "樣品盤檢測系統啟動失敗",
            f"python: {sys.version}",
            f"executable: {sys.executable}",
            f"app_root: {APP_ROOT}",
            f"data_root: {DATA_ROOT}",
            f"error_type: {type(exc).__name__}",
            f"error: {exc}",
            "",
            traceback.format_exc(),
        ]
        log_path.write_text("\n".join(details), encoding="utf-8")
        logging.exception("application_start_failed")
        return log_path
    except OSError:
        fallback = Path(os.environ.get("TEMP") or ".") / f"sample_plate_startup_error_{datetime.now():%Y%m%d-%H%M%S}.log"
        fallback.write_text(traceback.format_exc(), encoding="utf-8")
        return fallback


def _pause_before_exit() -> None:
    if os.environ.get("SAMPLE_PLATE_NO_PAUSE"):
        return
    try:
        input("按 Enter 關閉視窗...")
    except EOFError:
        time.sleep(15)


def _open_browser(url: str) -> None:
    time.sleep(1.2)
    webbrowser.open(url)


if __name__ == "__main__":
    multiprocessing.freeze_support()
    run()
