# 樣品盤檢測系統

這是本機執行的樣品盤檢測工具，包含數量計算與瑕疵測試。手機與筆電在同一個 Wi-Fi 時，可用手機瀏覽器開啟筆電顯示的網址，上傳照片並取得計數與標記結果。

目前版本記錄在 `VERSION`。

## 客戶版啟動

客戶電腦不需要安裝 Python。請交付 `customer_release/樣品盤檢測系統_<版本>.zip`，不要交付 GitHub 原始碼、`run_server.bat`，也不要只複製單一 exe。解壓後執行 `樣品盤檢測系統_<版本>.exe`，並保留 exe 旁邊的 `_internal` 資料夾。從 1.3 起，客戶 zip 只保留必要執行檔案，不附使用說明。

啟動後終端機會顯示本機網址與區網網址，例如：

```text
Local: http://127.0.0.1:5000
LAN:   http://192.168.x.x:5000
```

若 5000 已被占用，程式會自動改用下一個可用 port，請以啟動畫面顯示的網址為準。若手機連不上，請確認手機與筆電在同一個 Wi-Fi，並允許 Windows 防火牆開放該程式或該 port。若啟動畫面顯示多個手機網址，請逐一嘗試。

## 開發啟動

```bat
run_server.bat
```

## 打包 exe

```bat
powershell -ExecutionPolicy Bypass -File release_scripts\build_exe.ps1
```

打包結果會在 `packaged_app/樣品盤檢測系統_<版本>/`。交付客戶時請壓縮整個資料夾，不要只複製單一 exe。

若要直接產生客戶交付 zip：

```bat
powershell -ExecutionPolicy Bypass -File release_scripts\make_release_zip.ps1
```

輸出檔會在 `customer_release/樣品盤檢測系統_<版本>.zip`。客戶 zip 內容只應包含最外層 exe 與 `_internal` 資料夾。

## 版本發布

版本號採用 `1.0`、`1.1`、`1.2`、`2.0` 這種格式。小改動小數點後加一，例如 `1.2 -> 1.3`；大改動整數位加一，小數點後從 0 開始，例如 `1.2 -> 2.0`。每個可交付段落完成後，使用發布腳本更新版本、打包、commit、tag 並推送到 GitHub：

```powershell
powershell -ExecutionPolicy Bypass -File .\release_scripts\publish_version.ps1 -Version 1.1 -Message "Release version 1.1"
```

版本規則請看 `project_documents/VERSIONING.md`，版本差異請看 `CHANGELOG.md`。

若只是中途階段成果，不建立新版本 tag，使用：

```powershell
powershell -ExecutionPolicy Bypass -File .\release_scripts\publish_stage.ps1 -Message "描述這次階段成果"
```

## 目錄結構

- `sample_plate_web/`：網頁介面與 Flask 服務。
- `sample_plate_engine/`：計數、瑕疵辨識、模型管理與標記圖產生。
- `trained_models/`：正式模型檔。
- `quality_evaluation/`：測試與評估腳本。
- `project_documents/`：架構、計畫、模型紀錄與客戶使用說明。
- `release_packaging/`：PyInstaller 打包設定。
- `release_scripts/`：開發與交付打包腳本。
- `packaged_app/`：打包後的 exe 資料夾，不上傳 GitHub。
- `customer_release/`：給客戶的 zip，使用 Git LFS 管理；只保留正式版本 zip。
- `records/`、`logs/`：本機執行紀錄，不上傳 GitHub；若 exe 資料夾不可寫，會改存到使用者資料夾。

## API

- `GET /`
- `GET /health`
- `GET /model_status`
- `POST /count`
- `POST /detect`
- `POST /feedback`
- `GET /records/recent`

## 模型狀態

目前已接入並打包：

- `trained_models/yolo_disc.pt`
- `trained_models/defect_svm.xml`

YOLO 是主要計數流程；OpenCV Hough 只作模型不可用時的備援。SVM 是目前瑕疵分類流程，不依賴 TFLite runtime。瑕疵模型只在黃底樣品圖啟用，其他背景會略過瑕疵判斷以降低誤報。

## 測試

```powershell
.\.venv\Scripts\python.exe .\quality_evaluation\benchmark.py --source-dir "C:\Users\chuji\Desktop\樣品盤\ai\dataNew1" --limit 30 --mode count
.\.venv\Scripts\python.exe .\quality_evaluation\benchmark.py --source-dir "C:\Users\chuji\Desktop\樣品盤\ai\dataNew1" --limit 10 --mode detect
```

測試會輸出 CSV 與標記圖到 `quality_evaluation/results/`。目前 CSV 是系統預測結果；準確率需以人工標註資料為準。
