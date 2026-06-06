# 樣品盤檢測系統專案計畫

## 1. 專案目標

建立一套可在 Windows 本機執行的 Flask Web 系統，讓工廠人員用手機瀏覽器拍照上傳後，自動完成：

- 樣品盤內碟片計數
- 好品 / 瑕疵品判定
- 以綠色標記好品、紅色標記瑕疵品
- 回傳總數、好品數、瑕疵品數與標記後圖片

目標不是只讓少數測試圖成功，而是讓系統在現場常見條件下穩定可用：不同手機、不同光線、不同背景、散落碟片、黃色托盤大量堆疊、100 到 300 顆密集排列。

現場使用優先順序：

- 計數結果不能偏多。若模型不確定，寧可標示「需人工確認」，不要把不確定物件算進總數。
- 瑕疵品可以多報，不能少報。破損與變形要優先抓出來，即使多一些人工複查也可接受。
- 功能重點放在數量計算精準，其次才是瑕疵分類。
- 等待時間不能過長，目標客戶端是一般文書筆電，不能假設有獨立 GPU。
- 部署要簡單，客戶端應能用一鍵啟動或簡單安裝流程完成。

## 2. 目前狀態摘要

已知專案資料來源：

- 需求紀錄：`C:\Users\chuji\Desktop\樣品盤\REQUIREMENTS.md`
- 舊規格：`C:\Users\chuji\Desktop\樣品盤\PROJECT_SPEC.md`
- 圖片資料：`C:\Users\chuji\Desktop\樣品盤\ai\dataNew1`
- 瑕疵分類資料：
  - `training\good`: 761 張
  - `training\bad`: 20 張
- 原始 jpg 總數：約 909 張
- 已有模型：`trained_models\yolo_disc.pt`
- 已有 Web 架構：Flask + 手機瀏覽器單頁面

目前已嘗試過：

- HoughCircles 自動半徑估算
- 兩階段 Hough + 補抓
- HSV / 亮度 / 彩度背景過濾
- 黃色背景 Watershed 分割
- YOLOv8 / YOLO11 訓練方向
- SVM / TFLite 瑕疵分類方向

主要問題：

- Hough 對陰影、木紋、金屬雜物仍容易受干擾
- Watershed 在黃色托盤密集堆疊時會漏算
- 瑕疵資料嚴重不平衡，`bad` 樣本太少
- 目前缺少固定驗收集與量化指標，難以判斷每次改動是否真的變好
- 缺少人工確認過的正確數量，因此需要先由系統預標，再由使用者確認修正

## 3. 建議總體策略

採用「深度學習主流程 + 傳統 CV 備援 + 固定驗收集」。

### 3.1 計數主流程

優先使用 YOLO 類模型偵測碟片，原因是：

- 現場背景變化大，Hough 會被圓形邊緣與陰影誤導
- YOLO 能學到碟片外觀，不只依賴幾何圓形
- 後續可直接升級為多類別模型，例如 `good_disc`、`bad_disc`

建議流程：

1. 上傳圖片後先縮圖到合理推論尺寸。
2. 使用 YOLO 偵測所有碟片位置。
3. 對重疊框做 NMS 與幾何合理性過濾。
4. 使用偏保守的計數策略：低信心候選物不直接納入總數，而是標成「待確認」。
5. 若 YOLO 模型不存在或載入失敗，才退回 Hough。
6. 若偵測到黃色托盤且 YOLO 信心不足，進入黃色托盤專用流程。

計數策略要避免偏多：

- NMS 要偏嚴格，避免同一顆被重複計算。
- 同一位置的重疊偵測只保留最高信心結果。
- 低信心候選可畫橘色框，但不計入正式總數。
- 結果可分成 `count_confirmed` 與 `count_review`，現場主要顯示 confirmed count。
- 若 review 數量過多，回傳 warning，提示需人工確認。

### 3.2 黃色托盤密集計數

Watershed 可保留作為備援，但不建議再把它當成最終主解法。密集堆疊時，單純距離轉換分不開是演算法限制。

建議優先嘗試兩個方向：

1. **YOLO 重新訓練，強化黃色托盤樣本**
   - 把黃色托盤密集圖納入標註資料。
   - 使用較高解析度訓練，例如 `imgsz=1024` 或 `1280`。
   - 推論時可加入 tile inference，把大圖切成重疊小塊偵測，再合併結果。

2. **參考樣本 / 模板式密集計數作為研究支線**
   - 適合黃色托盤裡碟片形狀、尺寸相對穩定的情境。
   - 可研究 CountZES 類型方法，或先做簡化版：使用單顆參考碟片尺寸估算局部峰值與中心點。
   - 這條路線不要阻塞 MVP，等 YOLO 密集場景表現仍不足時再投入。

### 3.3 瑕疵偵測主流程

建議不要一開始就把「偵測位置」和「好壞分類」全部交給同一個模型，因為目前 `bad` 樣本只有 20 張，資料量太少。

建議採兩階段：

1. YOLO 偵測碟片位置。
2. 將每顆碟片 crop 成固定尺寸，交給瑕疵分類器判斷 good / bad。

短期可保留 SVM / TFLite，但中期建議訓練輕量 CNN 分類器：

- 輸入：單顆碟片 crop
- 類別：`good`、`bad`
- 輸出：分類結果 + 信心分數
- 可匯出 ONNX 或 TFLite，方便 CPU 推論

等 `bad` 樣本累積到至少 100 到 300 張後，再評估是否改為 YOLO 多類別偵測。

瑕疵分類策略要避免漏報：

- 破損、變形為優先支援的壞品類型。
- 分類門檻應偏向提高 bad recall。
- 低信心但疑似異常者標成 bad 或 suspect，交由人工複查。
- 瑕疵統計可分成 `bad` 與 `suspect`，但 UI 上要讓使用者知道哪些需要人工看。

## 4. 推薦系統架構

```text
手機瀏覽器
  |
  |  image upload
  v
Flask API
  |
  +-- /count
  |     |
  |     +-- image_preprocess
  |     +-- disc_detector
  |     +-- result_renderer
  |
  +-- /detect
        |
        +-- image_preprocess
        +-- disc_detector
        +-- crop_extractor
        +-- defect_classifier
        +-- result_renderer
```

建議模組拆分：

```text
sample_plate_web/
  server.py
  static/
    index.html

sample_plate_engine/
  detectors/
    yolo_detector.py
    hough_fallback.py
    yellow_tray_counter.py
  classifiers/
    defect_classifier.py
    svm_classifier.py
    tflite_classifier.py
  pipeline/
    count_pipeline.py
    defect_pipeline.py
    render_result.py
  training/
    prepare_detection_dataset.py
    prepare_defect_dataset.py
    train_yolo_colab.ipynb
    train_defect_classifier.py

quality_evaluation/
  benchmark.py
  metrics.py
  cases.csv
```

## 5. 資料整理計畫

### 5.1 建立固定驗收集

先從現有圖片中挑出 30 到 50 張，建立不可隨意更動的驗收集。

驗收集應包含：

- 白紙背景
- 木頭桌面
- 灰布背景
- 陰影明顯
- 有夾子、訂書針或雜物
- 黃色托盤少量
- 黃色托盤密集 100 到 300 顆
- 有瑕疵品
- 無瑕疵品

建立 `quality_evaluation/cases.csv`：

```csv
image_path,scene_type,expected_total,expected_good,expected_bad,expected_suspect,pred_total,pred_review,confirmed,notes
external_sample_data/xxx.jpg,wood_table,,,,,32,1,no,light shadow
external_sample_data/yyy.jpg,yellow_tray_dense,,,,,302,8,no,dense tray
```

因為目前無法先提供每張圖正確數量，採用「系統預標 → 人工確認」流程：

1. 系統先對圖片產生預測結果與標記圖。
2. 使用者檢查標記圖，填入正確總數、好品數、瑕疵數。
3. 若系統多算，記錄是哪一類誤判：陰影、重疊、木紋、雜物、重複框。
4. 若系統少算，記錄漏掉場景：密集、遮擋、模糊、邊緣、低對比。
5. 被確認過的資料才納入正式驗收集。

### 5.2 瑕疵資料補強

目前 `bad` 只有 20 張，不足以可靠訓練分類器。

短期目標：

- bad crop 至少補到 100 張
- good / bad 比例先控制在 3:1 以內
- 每張 bad 圖確認是否真的包含瑕疵，不要混入標錯樣本
- bad 優先收集破損與變形，不先擴散到太多瑕疵定義

中期目標：

- bad crop 300 張以上
- 收集不同瑕疵型態：缺角、破裂、變形、半片殘片
- 每一類瑕疵至少 30 張

### 5.3 標註原則

計數資料：

- 每一顆完整可見碟片都標 bbox
- 被遮住但中心可判斷者仍標
- 太小、模糊、邊界不明者標註備註

瑕疵資料：

- 單顆 crop 只放一個主要碟片
- crop 外圍保留少量背景，避免模型只學到裁切邊緣
- good / bad 命名規則固定

## 6. 開發階段

### Phase 0：基準盤點與可重現測試

目標：先能量化目前系統表現。

工作項目：

- 整理可執行環境與 requirements
- 建立 `quality_evaluation/cases.csv`
- 實作 benchmark script
- 對現有 YOLO、Hough、Watershed、SVM 跑一次完整驗收
- 輸出每張圖的計數誤差、瑕疵誤差與耗時
- 產生預標記圖，讓使用者直接確認與修正

交付物：

- `quality_evaluation/cases.csv`
- `quality_evaluation/benchmark.py`
- `quality_evaluation/results_baseline.csv`

完成條件：

- 任一演算法調整後，都能用同一批圖重跑比較

### Phase 1：穩定計數 MVP

目標：讓一般散落場景與低密度托盤可穩定計數。

工作項目：

- 整理 YOLO 推論模組，統一輸出格式
- 加入推論錯誤處理與模型載入狀態
- 對 Hough fallback 做隔離，避免主流程混亂
- 加入 tile inference 選項，處理高解析度與密集小物件
- 統一畫圖、編號、count overlay

驗收指標：

- 散落場景 count MAE <= 2
- 非密集托盤 count MAE <= 5
- 單張手機照片 CPU 推論時間 <= 3 秒
- API 不因單張錯圖 crash
- 多算率優先壓低：false positive count 必須低於 false negative count

### Phase 2：黃色托盤密集場景優化

目標：降低 100 到 300 顆密集排列的漏算。

工作項目：

- 建立黃色托盤專用驗收集
- 重新標註密集托盤圖片
- 使用 YOLO11n / YOLO11s 比較速度與準確率
- 實作 tile inference + overlap merge
- 保留 Watershed 作為低信心警告或輔助估算
- 當模型結果與密度估算差距過大時，回傳「需人工確認」狀態

驗收指標：

- 黃色托盤密集場景 count MAPE <= 5% 到 8%
- 305 顆等已知案例誤差 <= 15 顆
- 能標出低信心或疑似漏算圖片

### Phase 3：瑕疵分類器升級

目標：把好壞品判定從規則 / SVM 升級成穩定的 crop 分類流程。

工作項目：

- 清理 `dataNew1/training/good` 與 `bad`
- 補足 bad 樣本
- 實作 crop dataset splitter：train / val / test
- 訓練輕量 CNN 分類器
- 匯出 ONNX 或 TFLite
- Flask `/detect` 改成 detector + classifier pipeline
- 對低信心分類做標記，例如橘色或回傳 warning

驗收指標：

- bad recall >= 90%
- bad precision >= 70% 到 80%
- good 誤判成 bad 的比例可接受，優先不要漏掉瑕疵
- 每顆 crop 分類平均 <= 20 ms CPU

### Phase 4：前端與現場使用優化

目標：讓現場人員拿手機能穩定使用。

工作項目：

- 前端壓縮上傳圖片，減少傳輸與後端處理時間
- 顯示處理中狀態
- 顯示 confirmed count / review count / good / bad / suspect / warning
- 顯示模型版本與推論耗時
- 支援重新拍照
- 後端保留最近 N 筆結果，方便追查錯誤案例

驗收指標：

- 手機瀏覽器可直接拍照上傳
- 圖片超過大小限制時有清楚錯誤
- 後端錯誤不會讓前端卡住

### Phase 5：部署與維護

目標：讓 Windows 本機能穩定開機後使用。

工作項目：

- 製作一鍵啟動 `.bat` 或 PowerShell script
- 固定 Python 版本與 requirements
- 加入 `/health` 與 `/model_status`
- 記錄每次推論的圖片 hash、結果、耗時、模型版本
- 建立模型更新流程
- 優先支援一般文書筆電 CPU 推論
- 提供離線安裝包或固定版本依賴，避免客戶現場安裝時需要重新下載大量套件

交付物：

- `run_server.bat`
- `requirements.txt`
- `README.md`
- `project_documents/MODEL_CHANGELOG.md`

## 7. 驗收指標

### 計數

| 場景 | 指標 |
|---|---|
| 散落背景 | MAE <= 2 |
| 一般黃色托盤 | MAE <= 5 |
| 密集黃色托盤 | MAPE <= 5% 到 8% |
| 高風險圖片 | 能回傳 warning |
| 多算控制 | false positive count 優先低於 false negative count |
| 不確定候選 | 不直接納入正式總數，改列 review |

### 瑕疵

| 指標 | 目標 |
|---|---|
| bad recall | >= 90% |
| bad precision | >= 70% 到 80% |
| good / bad 統計 | 與人工標註一致或可接受偏差 |
| 低信心樣本 | 必須可追蹤 |
| 支援瑕疵 | 優先支援破損、變形 |

### 效能

| 項目 | 目標 |
|---|---|
| 單張圖片計數 | <= 3 秒 |
| 單張圖片瑕疵偵測 | <= 5 秒 |
| API 穩定性 | 錯圖不 crash |
| 手機操作 | 不需安裝 app |
| 客戶端硬體 | 一般文書筆電 CPU 可執行 |

## 8. 風險與處理方式

| 風險 | 影響 | 處理方式 |
|---|---|---|
| bad 樣本太少 | 瑕疵漏判或亂判 | 先補資料，再訓練分類器 |
| 黃色托盤太密 | 計數偏低 | YOLO tile inference + 專用標註集 |
| 計數偏多 | 現場結果不可接受 | 保守門檻 + 重疊去重 + review 候選不計入正式總數 |
| 光線與陰影變化大 | 偵測不穩 | 驗收集納入陰影場景，資料增強 |
| CPU 推論太慢 | 現場等待過久 | 使用 YOLO11n、縮圖、tile 只在必要時啟用 |
| 模型信心不足 | 結果不可信 | 回傳 warning，不假裝結果一定正確 |
| 前端上傳原圖太大 | 延遲高 | 手機端先壓縮圖片 |
| 客戶端部署麻煩 | 現場導入成本高 | 一鍵啟動、固定 Python/依賴、離線安裝包 |

## 9. 優先級

### 必做

1. 建立固定驗收集與 benchmark。
2. 整理 YOLO 計數主流程。
3. 建立預標記與人工確認流程。
4. 整理保守計數策略，避免正式結果偏多。
5. 補足瑕疵 bad 樣本。
6. 實作 detector + classifier 的 `/detect` pipeline。
7. 加入錯誤處理、warning、耗時紀錄。

### 應做

1. 黃色托盤 tile inference。
2. 模型版本管理。
3. 前端壓縮上傳。
4. 最近結果紀錄。
5. 一鍵部署與離線安裝包。

### 可延後

1. CountZES 類方法研究。
2. 影片串流偵測。
3. 多使用者管理。
4. 雲端資料同步。

## 10. 建議下一步

第一步不要再直接改演算法參數，先做「驗收集 + benchmark」。原因是目前已經有多次嘗試紀錄，但沒有固定量化比較，很容易修好一張圖、弄壞另一張圖。

建議立即執行：

1. 從 `ai\dataNew1` 挑 40 張代表性圖片。
2. 先由現有系統產生預標記圖與預測數量。
3. 使用者看標記圖確認，填入正確 `expected_total`、`expected_good`、`expected_bad`。
4. 寫 `quality_evaluation/benchmark.py`，一次跑完整資料集。
5. 產生 baseline 結果，特別分開統計多算與少算。
6. 再開始改 YOLO / Watershed / 瑕疵分類。

完成這一步後，每次優化都能用數據判斷是否真的更好。
