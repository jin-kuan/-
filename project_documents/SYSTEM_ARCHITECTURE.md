# 樣品盤檢測系統架構規格書

## 1. 文件目的

本文件定義樣品盤檢測系統的正式架構。內容聚焦於系統模組、資料流程、模型策略、部署方式、回報機制與驗收標準，不包含程式實作細節。

## 2. 已確認需求

### 2.1 使用場景

- 使用者以手機瀏覽器拍照或選圖。
- 後端執行於客戶端 Windows 筆電。
- 手機與筆電在同一個區域網路中連線使用。
- 不需要安裝手機 App。
- 基本上單台筆電對單支手機，不以多人併發為主要需求。

### 2.2 客戶端硬體

- 五年內 Intel i5 等級文書筆電。
- 無獨立顯示卡。
- 現場推論必須以 CPU-only 為前提。
- 不假設客戶端可使用雲端或 GPU。

### 2.3 核心功能優先級

1. 數量計算精準。
2. 等待時間不能過長。
3. 瑕疵偵測可輔助人工複查。
4. 部署與維護要簡單。

### 2.4 計數規則

- 計數範圍：整張照片。
- 主要場景：白色背景。
- 黃色托盤為次要但需支援場景。
- 每張圖不限制一定只有一個托盤，系統以整張照片可見碟片為偵測範圍。
- 重疊或被遮擋的碟片要算。
- 邊界被切到或不完整的碟片列為待確認，不直接納入正式數量。
- 計數容忍值：單張圖片最多 `+1 / -2`。
- 偏多風險必須嚴格控制，偏多容忍原則低於 `0.1%`。

### 2.5 瑕疵規則

- 瑕疵可多報，不能少報。
- 優先支援瑕疵類型：
  - 破損
  - 變形
- 疑似瑕疵應標示給人工複查，不應直接忽略。

### 2.6 紀錄保存

- 一般結果紀錄保留 30 天。
- 使用者標記有問題的資料永久保存。
- 不需要 Excel / CSV 報表匯出。
- 使用介面直接顯示數量與結果。

### 2.7 部署

- 可安裝 Python，但客戶交付目標應是 `.exe` 一鍵啟動或一鍵安裝。
- 防火牆與 port 狀態未知，因此 port 不應硬編碼成唯一選項。

## 3. 架構總覽

```text
手機瀏覽器
  |
  | HTTP upload
  v
Windows 筆電本機服務
  |
  +-- Web UI
  +-- Flask API
  +-- Count Pipeline
  +-- Defect Pipeline
  +-- Record Manager
  +-- Feedback Manager
  +-- Model Manager
```

系統採本機服務架構。模型推論、圖片處理、結果保存都在客戶端筆電完成。

## 4. 主要模組

### 4.1 Web UI

負責手機端操作畫面。

主要職責：

- 拍照或選擇圖片
- 上傳圖片
- 顯示處理狀態
- 顯示正式數量與待確認數量
- 顯示好品、瑕疵、疑似瑕疵
- 顯示標記後圖片
- 提供「回報問題」功能

### 4.2 Flask API

負責接收前端請求並協調後端流程。

主要 API 概念：

```text
GET  /
GET  /health
GET  /model_status
POST /count
POST /detect
POST /feedback
GET  /records/recent
```

API 回傳應包含：

- 結果數字
- 標記圖
- warning
- 處理耗時
- 模型版本
- record id

### 4.3 Count Pipeline

負責碟片數量計算。

```text
Image Input
  |
  v
Image Preprocess
  |
  v
Scene Detection
  |
  v
Disc Detector
  |
  v
Conservative Count Gate
  |
  +-- confirmed_discs
  +-- review_discs
  |
  v
Result Renderer
```

### 4.4 Defect Pipeline

負責瑕疵偵測。

```text
Image Input
  |
  v
Disc Detector
  |
  v
Disc Crop Extractor
  |
  v
Defect Classifier
  |
  +-- good
  +-- bad
  +-- suspect
  |
  v
Result Renderer
```

### 4.5 Record Manager

負責保存推論紀錄。

一般紀錄：

- 保留 30 天
- 逾期可自動清理

問題紀錄：

- 使用者標記後永久保存
- 不被自動清理
- 可被整理成問題包供後續模型優化使用

### 4.6 Feedback Manager

負責使用者問題回報。

回報時保存：

- 原圖
- 標記圖
- 系統預測結果
- 使用者輸入的正確數量
- 問題類型
- 備註
- 模型版本
- 處理耗時
- 時間
- 客戶端設備識別資訊

### 4.7 Model Manager

負責模型狀態與模型更新。

主要職責：

- 載入目前模型
- 顯示模型版本
- 檢查模型檔案是否存在
- 支援手動替換模型包
- 保留模型 changelog
- 避免未驗收模型直接上線

## 5. 計數架構

### 5.1 模型策略

主模型：

- YOLO11n 或同等 nano 級物件偵測模型
- CPU-only 推論
- 優先考慮 ONNX / OpenVINO 加速

備援：

- HoughCircles 僅作無模型或模型故障時備援
- Watershed 僅作黃色托盤輔助，不作最終主策略

黃色托盤：

- 次要場景
- 密集時可啟用 tile inference
- tile inference 只在必要時啟用，避免文書筆電過慢

### 5.2 保守計數閘門

為了避免偏多，偵測結果不可直接全部加總。必須經過 Conservative Count Gate。

正式計入 `confirmed_count` 的條件：

- 模型信心高
- 非邊界不完整物件
- 未與其他偵測框重複
- 幾何尺寸合理
- 中心與外觀符合碟片特徵
- 不屬於低信心或遮擋不明候選

列入 `review_count` 的條件：

- 邊界被切到
- 低信心
- 重疊嚴重
- 遮擋不明
- 密集場景中可能漏分或誤分
- 可能造成偏多的候選

正式輸出：

```text
confirmed_count = 正式數量
review_count    = 待確認數量，不直接納入正式數量
```

### 5.3 計數 UI 呈現

畫面應清楚區分：

- 正式數量
- 待確認數量
- 標記圖
- warning

建議顏色：

- confirmed：綠色
- review：橘色
- warning：黃色或紅色提示

## 6. 瑕疵架構

### 6.1 基本策略

瑕疵偵測採兩階段：

1. 先偵測每顆碟片位置。
2. 再將碟片 crop 送入瑕疵分類器。

不建議第一版直接把計數與瑕疵全部交給多類別 YOLO，原因是目前壞品資料量不足，且瑕疵判定比位置偵測更依賴細節。

### 6.2 分類結果

瑕疵分類器輸出：

```text
good
bad
suspect
```

規則：

- bad：明確破損或變形
- suspect：疑似破損、疑似變形、低信心異常
- good：高信心正常

因為瑕疵可多報不能少報，低信心異常不應直接判 good。

## 7. 資料與紀錄架構

### 7.1 目錄概念

```text
records/
  normal/
    yyyy-mm-dd/
      record_id/
        original.jpg
        marked.jpg
        result.json

  flagged/
    yyyy-mm-dd/
      record_id/
        original.jpg
        marked.jpg
        result.json
        feedback.json
```

### 7.2 result.json

每筆結果至少保存：

```json
{
  "record_id": "...",
  "timestamp": "...",
  "confirmed_count": 120,
  "review_count": 3,
  "good": 118,
  "bad": 2,
  "suspect": 1,
  "warnings": [],
  "model_version": "...",
  "processing_time_ms": 1800,
  "flagged": false
}
```

### 7.3 清理策略

```text
系統啟動或每日定時檢查 records
  |
  +-- normal 且超過 30 天 -> 可清理
  |
  +-- flagged -> 永久保存
```

## 8. 問題回報與模型優化架構

### 8.1 第一版策略

第一版不做完全自動訓練更新。採半自動流程：

```text
使用者回報問題
  |
  v
系統永久保存問題資料
  |
  v
匯出問題包
  |
  v
人工審查與修正標註
  |
  v
重新訓練模型
  |
  v
固定驗收集測試
  |
  v
通過後產生模型更新包
  |
  v
客戶端手動匯入或更新
```

### 8.2 不建議第一版全自動更新的原因

- 計數偏多容忍極低。
- 使用者回報資料可能未標註完整。
- 錯誤標註會讓模型退化。
- 新模型若未驗收就上線，會造成現場結果不穩。

### 8.3 問題包內容

問題包可為 zip，包含：

- 原圖
- 標記圖
- result.json
- feedback.json
- 模型版本
- 匯出時間

### 8.4 未來擴充

若客戶端允許連網，可擴充為：

```text
客戶端回報
  |
  v
中央伺服器收集問題案例
  |
  v
後台審查與訓練
  |
  v
發布新模型
  |
  v
客戶端下載模型更新
```

## 9. 部署架構

### 9.1 開發版

```text
Python
Flask
OpenCV
YOLO runtime
本機 venv
```

用途：

- 開發
- 測試
- 模型驗證
- 現場除錯

### 9.2 客戶版

目標：

- `.exe` 一鍵啟動或一鍵安裝
- 桌面捷徑
- 啟動後顯示手機連線網址
- 模型與設定檔放在 exe 旁邊，方便更新

建議結構：

```text
SamplePlateCounter/
  SamplePlateCounter.exe
  config.json
  trained_models/
    disc_detector.onnx
    defect_classifier.onnx
    model_manifest.json
  records/
  logs/
```

### 9.3 Port 與防火牆

因客戶現場 port 狀態未知，需支援：

- 預設 port：5000
- config 可改 port
- 若 port 被占用，提示使用者
- 啟動時顯示目前服務網址
- 顯示本機 IP，例如 `http://192.168.x.x:5000`

部署說明需包含：

- Windows 防火牆允許方式
- 手機與電腦需在同一 Wi-Fi
- 連不上時檢查 IP、port、防火牆

## 10. 效能策略

目標硬體為五年內 i5 無獨顯筆電，因此需採：

- YOLO11n 或同級小模型
- CPU-only 推論
- 手機端或後端圖片縮放
- ONNX / OpenVINO 優先評估
- tile inference 條件式啟用
- 避免每張圖都跑高成本流程

建議效能目標：

| 項目 | 目標 |
|---|---|
| 一般白色背景計數 | <= 3 秒 |
| 瑕疵偵測 | <= 5 秒 |
| 黃色托盤密集圖 | 可較慢，但需有處理中提示 |
| API 錯誤 | 不造成服務崩潰 |

## 11. 驗收標準

### 11.1 計數

| 項目 | 標準 |
|---|---|
| 單張誤差 | +1 / -2 |
| 偏多原則 | 嚴格控制，低於 0.1% |
| 邊界碟片 | 進 review，不直接算正式數量 |
| 重疊 / 遮擋 | 要算 |
| 不確定候選 | 進 review |

### 11.2 瑕疵

| 項目 | 標準 |
|---|---|
| 瑕疵策略 | 可多報，不能少報 |
| 優先類型 | 破損、變形 |
| 低信心異常 | 進 suspect |

### 11.3 部署

| 項目 | 標準 |
|---|---|
| 客戶端 | 五年內 i5 無獨顯可執行 |
| 安裝 | 目標為 exe 一鍵啟動或一鍵安裝 |
| 手機使用 | 不需安裝 App |
| 紀錄 | 一般 30 天，flagged 永久 |

## 12. 主要風險

| 風險 | 影響 | 架構處理 |
|---|---|---|
| 計數偏多 | 現場不可接受 | 保守計數閘門、review_count |
| 密集重疊漏算 | 數量偏低 | tile inference、專用資料、review warning |
| CPU 太慢 | 使用體驗差 | 小模型、縮圖、條件式高成本流程 |
| 瑕疵資料不足 | 分類不穩 | 先用 suspect 機制，逐步累積問題案例 |
| 客戶現場連不上 | 無法使用手機 | port config、防火牆說明、啟動顯示 IP |
| 自動更新造成退化 | 結果不穩 | 第一版採人工審查與驗收後更新 |

## 13. 架構結論

本系統應採「保守計數 + 可視化複查 + 問題回收」架構。

正式數量不能單純等於模型偵測數量，而應經過保守過濾後產生 `confirmed_count`。所有低信心、邊界、重疊不明、可能造成偏多的候選都應列入 `review_count`，讓使用者快速複查。

瑕疵偵測採「可多報不可漏報」策略，低信心異常進入 `suspect`。第一版不做全自動模型更新，而是透過使用者回報收集問題案例，再由人工審查、重新訓練、固定驗收集測試後發布模型更新。

部署上以五年內 i5 無獨顯文書筆電為基準，客戶版目標為 `.exe` 一鍵啟動或一鍵安裝，並支援可設定 port、結果保存、問題永久留存與後續模型包更新。
