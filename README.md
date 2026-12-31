# SOYAL Access Control

將 SOYAL 門禁控制器整合至 Home Assistant，在本地網路控制門鎖、查看紀錄並接收通知。

## 功能

- 單次開門、常開與解除常開，常開可設定超時自動解除
- 約 0.2 秒更新一次門鎖解鎖狀態
- 自動同步刷卡、密碼、密碼錯誤與出門紀錄，保存在本機
- 專用 Dashboard 卡片，含最近事件與歷史查詢
- 人員名稱、手機通知、完整備份與還原
- 自動搜尋控制器站號，斷線自動重連

不需要 Helper、SQL 整合、資料庫路徑，也不需要貼上 Dashboard YAML。

## 支援設備

需要 Home Assistant 2026.8.0 或更新版本。

| 控制器 | 連線方式 | TCP 埠 | 狀態 |
| --- | --- | --- | --- |
| RS485 型 | `Home Assistant → TCP Gateway → RS485 → SOYAL` | 依 Gateway，EP-E300-485 為 502 | AR-725E 站號 01、02 已實機驗證 |
| 網路型 | `Home Assistant → SOYAL` | 1621 | AR331E／725Ev2 韌體 4.5 已實機驗證 |

每個 Gateway 只能監控一台控制器。多台控制器請各自使用獨立的 Gateway 或通訊通道。網路型控制器請使用固定 IP，多台時須先改成不同的 IP。

## 安裝

1. 在 HACS 的「自訂儲存庫」加入 `https://github.com/JK0526/ha-soyal-access`，類型選 **Integration**。
2. 下載 **SOYAL Access Control**，然後重新啟動 Home Assistant。
3. 到「設定 → 裝置與服務 → 新增整合」，搜尋 **SOYAL Access Control**，填入下列設定。

| 欄位 | 設定 |
| --- | --- |
| Gateway 主機 | Gateway 或網路型控制器的 IP 位址 |
| TCP 埠 | RS485 Gateway 預設 502，網路型控制器為 **1621** |
| 門禁控制器站號 | 不確定時留空，自動搜尋 1–16，找不到時可再搜尋 1–254 |

搜尋只讀取狀態，不會開門。之後要變更設定，請使用整合的「重新設定」。切換站號前，請先確認現場並解除常開。

## 加入卡片

1. 在 Dashboard 按「編輯 → 新增卡片 → 以面板搜尋」，搜尋 **SOYAL**，選擇「SOYAL 門禁」。
2. 選擇要顯示的內容後儲存。

| 選項 | 說明 |
| --- | --- |
| 門禁裝置 | 只有一台時可以不選 |
| 控制 | 完整、只有解鎖（開門前會確認）、不顯示 |
| 最近事件 | 最新 40 筆 |
| 歷史查詢 | 依日期及人員查詢，最多列出 100 筆 |

卡片夠寬時會自動分欄，也可以新增多張卡片，每張只開一個區塊。編輯 Dashboard 時，卡片的操作會停用。

## 設定人員名稱

到「設定 → 裝置與服務 → SOYAL Access Control」，按該筆 Gateway 的齒輪，選「人員名稱」，在編號旁填入名稱。編號會在第一次刷卡或用密碼開門後出現。

## 接收手機通知

1. [在 Home Assistant 匯入「SOYAL 門禁通知」藍圖](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FJK0526%2Fha-soyal-access%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fsoyal_access%2Fdoor_notification.yaml)。
2. 選擇門禁、要通知的事件與手機後儲存。人員與時段可以不填。

通知通常在事件發生後數秒內送出。每支手機建立一個自動化。HA 離線期間累積的舊紀錄會保存，但不會補發通知。

## 備份與換主機

- **重新加入整合**：移除整合不會刪除門禁紀錄。用相同站號重新加入時，會詢問是否沿用舊紀錄。
- **下載備份**：到「設定 → 裝置與服務 → SOYAL Access Control」，按齒輪，選「下載完整備份」。請用電腦操作，僅限管理員。
- **換到新主機**：先停用舊主機的整合，再於新主機新增 Gateway，展開「從備份還原」並選擇備份檔。站號可以留空。

備份檔含姓名與進出時間，請妥善保存。還原只能在新增 Gateway 時使用，不會與現有紀錄合併。備份不包含常開超時設定，還原後請重新確認。備份檔上限為 100 MB。

## 更新

更新前請先備份，然後在 HACS 直接更新並重新啟動，不需要刪除整合。若畫面沒有改變，請重新整理瀏覽器，或完全關閉再開啟手機 App。

從 v0.8.0 升級時，既有設定、實體與紀錄都會保留，舊的 Dashboard 與查詢自動化仍可使用。確認新卡片正常後，可自行移除舊的查詢自動化、4 個 Helper 與 SQL 整合。

## 注意事項

- 請勿將本整合或通知作為唯一的保全措施。HA 停機、網路或手機推播中斷時不會通知。
- HA 停機、整合未載入或通訊異常時，無法保證常開準時解除。
- 解鎖狀態來自控制器輸出訊號，無法據此判定實際門扇或鎖舌位置。
- 請避免其他程式同時使用相同的 Gateway。
- 紀錄時間來自控制器，請定期確認控制器時間正確。網路型控制器可在其網頁的 Clock 頁校時，斷電後請再確認一次。
- SOYAL 通訊沒有加密或驗證，同一網路內的設備都可能送出開門指令。請勿將 502 或 1621 埠開放至網際網路，並更換控制器網頁的出廠密碼。

## 自動化進階用法

自行撰寫自動化時，觸發條件選擇「門禁事件」實體，事件類型如下。屬性 `user_name`、`user_address` 為人員名稱與編號，沒有人員時為空值。

| 類型 | 事件 |
| --- | --- |
| `card_access`、`pin_access`、`egress` | 刷卡、密碼、出門按鈕 |
| `invalid_user_pin` | 密碼錯誤 |
| `ha_pulse_open`、`ha_hold_open`、`ha_release_open` | HA 單次開門、常開、解除常開 |
| `ha_hold_open_timeout` | 常開超時解除 |
| `unknown_event` | 其他事件 |

動作 `soyal_access.query_history` 可取得歷史紀錄。所有欄位都可以不填，預設查詢今天。

```yaml
action: soyal_access.query_history
data:
  start_date: "2026-12-22"
  user_address: 2
response_variable: history
```

## 其他文件

[版本紀錄](CHANGELOG.md) · [架構說明](docs/architecture.md)

## License

本專案採用 [MIT](LICENSE) 授權。
