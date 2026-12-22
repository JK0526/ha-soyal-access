# SOYAL Access Control

Home Assistant 自訂整合，控制真實門鎖。以繁體中文回覆使用者。架構見 `docs/architecture.md`。

## 不可破壞

- 既有 SQLite 紀錄：不更改檔案位置，不刪除、不重建、不覆寫。沿用舊紀錄時只能改名，且目標不得已存在。歷史查詢一律唯讀開啟。
- 既有實體的 Unique ID。
- FIFO 順序：先保存、再驗證輪詢、最後刪除。
- 結果不明的門鎖指令不自動重送。
- 每個 Gateway 只監控一台控制器。
- 卡片只負責顯示與呼叫 HA 動作，安全檢查留在整合。卡片載入失敗不得影響門禁。

## 測試

```bash
ruff check custom_components tests
python -m pytest -q
node --check custom_components/soyal_access/frontend/soyal-access-card.js
```

不要對實體 Gateway 執行測試，也不要在測試中開門。

提交前若已對完全相同的內容跑完上述三項並全部通過，在 commit 訊息最後一段加上紀錄：

```text
Tested: HA 2026.10.4, Python 3.14, pytest 169 passed 2 skipped, ruff, node --check
```

紀錄只對該 commit 有效。沒有實際執行、只跑部分測試，或測試後又改過檔案，都不可加上。

## 發布流程

只在使用者明確要求「發布 vX.Y.Z」時執行，任何一項不符就停止並說明，不要自行修正或強制推送：

1. `git fetch origin --tags`。工作目錄必須沒有未提交的修改，且與遠端分支相同（正式版為 `main`，預發布版為功能分支）。
2. `custom_components/soyal_access/manifest.json` 的 `version` 與要求的版本相同，`CHANGELOG.md` 有該版本段落。
3. 該 tag 與 Release 尚未存在。
4. 查看要發布的 commit 是否有測試紀錄：`git log -1 --format='%(trailers:key=Tested)'`。
   - 有紀錄：不重跑測試，直接繼續，並在回報中引用該紀錄。
   - 沒有紀錄：執行完整測試。環境無法執行時，告知使用者並詢問是否繼續。
5. 將該版本的 CHANGELOG 段落存成暫存檔，建立 Release：

   ```bash
   gh release create vX.Y.Z --repo JK0526/ha-soyal-access \
     --target "$(git rev-parse HEAD)" \
     --title "SOYAL Access Control vX.Y.Z" --notes-file <暫存檔> --prerelease
   ```

   版本含 `-beta` 或 `-rc` 時必須加 `--prerelease`。正式版改用 `--latest`，且該 commit 必須是 `origin/main` 的最新 commit。
6. 確認 tag 指向正確的 commit，回報 Release 網址。
