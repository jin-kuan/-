# Model Changelog

## dev-yolo-svm

- 接入舊專案已測試可載入的 `trained_models/yolo_disc.pt`。
- 接入舊專案已測試可載入的 `trained_models/defect_svm.xml`。
- YOLO 成為主要計數 detector；OpenCV Hough 只作模型不可用時 fallback。
- SVM 成為瑕疵分類器；不再依賴舊專案的 TFLite runtime。
- 2026-06-06：重訓瑕疵 SVM，改用候選盤裁切特徵。裁切資料評估 bad 20/20、good 760/761；黃底整圖瑕疵樣本 `/detect` 回傳瑕疵 8、疑似 2。非黃底場景會略過瑕疵模型，避免把桌面或灰白背景假候選誤報成瑕疵。

## dev-hough-fallback

- 初始開發版。
- 尚未整合正式 YOLO / ONNX 碟片偵測模型。
- 尚未整合正式瑕疵分類模型。
- 計數暫以 OpenCV HoughCircles 作為可啟動與預標記用的備援流程。
- 瑕疵分類模型缺少時，review 候選會保守標示為 suspect。
