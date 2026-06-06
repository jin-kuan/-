# 樣品盤檢測系統 1.0

這是本機執行的樣品盤檢測工具，包含數量計算與瑕疵測試。手機與筆電在同一個 Wi-Fi 時，可用手機瀏覽器開啟筆電顯示的網址，上傳照片並取得計數與標記結果。

目前版本：`1.0`

## 客戶版啟動

打包後執行 `樣品盤檢測系統_1.0.exe`，程式會自動開啟瀏覽器。

啟動後終端機會顯示本機網址與區網網址，例如：

```text
Local: http://127.0.0.1:5000
LAN:   http://192.168.x.x:5000
```

若手機連不上，請確認手機與筆電在同一個 Wi-Fi，並允許 Windows 防火牆開放 Python 或該 port。

## 開發啟動

```bat
run_server.bat
```

## 打包 exe

```bat
powershell -ExecutionPolicy Bypass -File release_scripts\build_exe.ps1
```

打包結果會在 `packaged_app/樣品盤檢測系統_1.0/`。交付客戶時請壓縮整個資料夾，不要只複製單一 exe。

若要直接產生客戶交付 zip：

```bat
powershell -ExecutionPolicy Bypass -File release_scripts\make_release_zip.ps1
```

輸出檔會在 `customer_release/樣品盤檢測系統_1.0.zip`。

## 目錄結構

- `sample_plate_web/`：網頁介面與 Flask 服務。
- `sample_plate_engine/`：計數、瑕疵辨識、模型管理與標記圖產生。
- `trained_models/`：1.0 版模型檔。
- `quality_evaluation/`：測試與評估腳本。
- `project_documents/`：架構、計畫、模型紀錄與客戶使用說明。
- `release_packaging/`：PyInstaller 打包設定。
- `release_scripts/`：開發與交付打包腳本。
- `packaged_app/`：打包後的 exe 資料夾，不上傳 GitHub。
- `customer_release/`：給客戶的 zip，不上傳 GitHub。
- `records/`、`logs/`：本機執行紀錄，不上傳 GitHub。

## API

- `GET /`
- `GET /health`
- `GET /model_status`
- `POST /count`
- `POST /detect`
- `POST /feedback`
- `GET /records/recent`

## 模型狀態

目前 1.0 已接入並打包：

- `trained_models/yolo_disc.pt`
- `trained_models/defect_svm.xml`

YOLO 是主要計數流程；OpenCV Hough 只作模型不可用時的備援。SVM 是目前瑕疵分類流程，不依賴 TFLite runtime。瑕疵模型只在黃底樣品圖啟用，其他背景會略過瑕疵判斷以降低誤報。

## 測試

```powershell
.\.venv\Scripts\python.exe .\quality_evaluation\benchmark.py --source-dir "C:\Users\chuji\Desktop\樣品盤\ai\dataNew1" --limit 30 --mode count
.\.venv\Scripts\python.exe .\quality_evaluation\benchmark.py --source-dir "C:\Users\chuji\Desktop\樣品盤\ai\dataNew1" --limit 10 --mode detect
```

測試會輸出 CSV 與標記圖到 `quality_evaluation/results/`。目前 CSV 是系統預測結果；準確率需以人工標註資料為準。
