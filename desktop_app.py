from __future__ import annotations

import threading
import time
import os
import webbrowser

from sample_plate_web.config import APP_ROOT, load_config
from sample_plate_web.network import get_lan_ip
from sample_plate_web.server import create_app


def main() -> None:
    config = load_config()
    port = int(config["port"])
    host = str(config.get("host", "0.0.0.0"))
    local_url = f"http://127.0.0.1:{port}/"
    lan_url = f"http://{get_lan_ip()}:{port}/"

    print(f"樣品盤檢測系統 {config['model_version']}")
    print(f"本機網址：{local_url}")
    print(f"手機網址：{lan_url}")
    print(f"資料紀錄：{APP_ROOT / 'records'}")
    print("關閉此視窗即可停止程式。")

    if not os.environ.get("SAMPLE_PLATE_NO_BROWSER"):
        threading.Thread(target=_open_browser, args=(local_url,), daemon=True).start()
    app = create_app()
    app.run(host=host, port=port, threaded=True)


def _open_browser(url: str) -> None:
    time.sleep(1.2)
    webbrowser.open(url)


if __name__ == "__main__":
    main()
