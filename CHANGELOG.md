# Changelog

## Unreleased

- 尚無。

## 1.2

- 修正客戶端 exe 啟動時可能出現 `PackageNotFoundError: werkzeug` 的打包缺 metadata 問題。
- 重新產生客戶交付 zip，版本號改為 1.2，避免與舊版 1.1 混淆。

## 1.1

- 版本管理流程建立：使用 `VERSION` 作為唯一版本來源，搭配 `release_scripts/publish_version.ps1` 發布到 GitHub。
- 增加啟動失敗日誌，客戶端閃退時可保留錯誤原因。
- 啟動時若 5000 連接埠被占用，會自動改用下一個可用連接埠。
- exe 資料夾不可寫入時，資料紀錄與日誌會改存到使用者資料夾，降低權限造成的啟動失敗。

## 1.0

- 完成樣品盤數量辨識。
- 完成瑕疵測試功能。
- 介面文字改為中文。
- 標記線條與數字樣式調整為客戶可辨識版本。
- 完成 Windows exe 與客戶交付 zip。
