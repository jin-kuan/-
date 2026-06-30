# 版本管理規則

## 版本格式

版本採用 `主版號.次版號`，例如：

- `1.0`：第一個可交付版本
- `1.1`、`1.2`：小幅功能、準確率、介面或流程改善
- `2.0`：較大的模型、流程或介面變更；主版號加一時，次版號從 `0` 開始
- `2.1`：2.x 之後的階段性改善

版本遞增規則：

- 小改動：小數點後加一，例如 `1.2 -> 1.3`。
- 大改動：整數位加一，小數點後歸零，例如 `1.2 -> 2.0`。

## 專案規則

- `VERSION` 是唯一版本來源。
- Git tag 使用 `v版本號`，例如 `v1.1`。
- 每個可交付段落完成後，需要：
  - 更新 `CHANGELOG.md`
  - 執行基本測試
  - 產生客戶 zip
  - commit 到 `main`
  - 建立版本 tag
  - push `main` 與 tag 到 GitHub

## 發布指令

```powershell
powershell -ExecutionPolicy Bypass -File .\release_scripts\publish_version.ps1 -Version 1.1 -Message "Release version 1.1"
```

若只是階段性備份，不建立新版本 tag，使用：

```powershell
powershell -ExecutionPolicy Bypass -File .\release_scripts\publish_stage.ps1 -Message "描述這次階段成果"
```

## Codex 工作規則

未來每完成一個明確段落，Codex 應主動執行版本管理流程：

- 一般階段：commit 並 push `main`
- 可交付版本：更新 `VERSION`、更新 `CHANGELOG.md`、打包測試、建立 tag、push `main` 與 tag
