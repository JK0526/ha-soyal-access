# SOYAL Access Control

將 SOYAL 門禁控制器整合至 Home Assistant。目前正式版為 **v0.8.0**。

## 功能介紹

- 本地 TCP／RS485 門禁控制
- 200 ms 解鎖輸出監控
- 單次開門、常開及解除常開
- 常開超時自動解除
- FIFO 自動同步門禁事件
- SQLite 本地歷史紀錄
- HA 操作及使用者紀錄
- 自訂站號 1–254
- TCP 自動重連

## 支援設備與連線架構

實機驗證設備為 **SOYAL AR-725E** 與 **EP-E300-485 Gateway**，已確認站號 01 與 02。

`Home Assistant → TCP Gateway → RS485 → SOYAL`

每個 Gateway 通訊端點僅監控一台控制器。多台控制器請使用獨立 Gateway 或獨立通訊通道。

## HACS 安裝方式

1. 在 HACS 的「自訂儲存庫」加入本專案，類型選 **Integration**。儲存庫網址為 `https://github.com/JK0526/ha-soyal-access`。
2. 下載 **SOYAL Access Control v0.8.0**，然後重新啟動 Home Assistant。
3. 到「設定 → 裝置與服務 → 新增整合」，搜尋 **SOYAL Access Control**。

## 整合設定方式

| 欄位 | 設定 |
| --- | --- |
| Gateway Host | Gateway 的 IP 位址或主機名稱 |
| TCP Port | Gateway 的 TCP 通訊埠，預設 502 |
| 門禁控制器站號 | 不確定時留空，自動搜尋 1–16（v0.9.0-beta.3 起）。也可直接輸入 1–254 |

搜尋站號只讀取狀態，不會開門。找不到時可再搜尋 1–254。變更設定請使用整合的「重新設定」。切換站號前，請先確認現場並解除原站號的常開狀態。

## 使用卡片（v0.9.0-beta.2）

不需要 Helper、自動化、SQL 整合或 YAML。

1. **填人員名稱**：到「設定 → 裝置與服務 → SOYAL Access Control」，按該筆 Gateway 的齒輪，在編號旁填入名稱。編號會在第一次刷卡或用密碼開門後出現。可以略過。
2. **新增卡片**：在 Dashboard 按「編輯 → 新增卡片 → 以面板搜尋」，搜尋 **SOYAL**，選擇「SOYAL 門禁」。
3. **選擇內容**後儲存。

| 選項 | 說明 |
| --- | --- |
| 門禁裝置 | 只有一台時可以不選 |
| 控制 | 完整、只有解鎖（開門前會確認）、不顯示 |
| 最近事件 | 最新 40 筆 |
| 歷史查詢 | 依日期及人員查詢，最多列出 100 筆 |

想在電腦上分成三欄，可以新增三張卡片，每張只開一個區塊。更新整合後若畫面沒有改變，請重新整理瀏覽器或重新開啟手機 App。

## 更新

更新前請先備份，並直接更新。**不要刪除整合再重新加入**，否則會改用新的空白資料庫。舊的 Dashboard、Helper、SQL 及自動化仍可使用，確認新卡片正常後再自行移除。

## 進階

自動化可呼叫動作 `soyal_access.query_history` 取得歷史紀錄。所有欄位都可以不填，預設查詢今天。

```yaml
action: soyal_access.query_history
data:
  start_date: "2026-12-22"
  user_address: 2
response_variable: history
```

v0.8.0 的 YAML 範本保留於 [examples](examples/README.md)，新安裝不需要使用。版本資訊見 [CHANGELOG.md](CHANGELOG.md)。

## 注意事項

- HA 停機、整合未載入或通訊異常時，無法保證常開超時功能準時解除。
- 解鎖輸出反映控制器訊號，無法據此判定實際門扇或鎖舌位置。
- 請避免其他程式同時主動操作相同 RS485 通訊通道。

## License

本儲存庫目前未附授權檔。
