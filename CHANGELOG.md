# 版本紀錄

版本來源為 [manifest.json](custom_components/soyal_access/manifest.json)。Git Tag 使用 `v` 前綴。預發佈使用 Semantic Versioning 的 `-beta.N` 或 `-rc.N`，正式版使用不帶預發佈後綴的版本。

## v0.9.0-beta.2

- 新增「SOYAL 門禁」專用卡片，安裝後自動出現在「新增卡片」清單，不需要貼 YAML、取代實體 ID 或加入 Dashboard 資源。
- 卡片可選擇控制方式（完整、只有解鎖、不顯示），並個別顯示最近事件與歷史查詢。版面依寬度自動排成一至三欄。
- 歷史查詢可選日期與人員，有新事件時自動更新。每台裝置的查詢條件各自獨立。
- 「只有解鎖」、啟用常開及變更超時保護需要確認。編輯 Dashboard 時停用所有操作。
- 有多台控制器而未指定裝置時不顯示按鈕，避免開錯門。
- 卡片載入失敗只記錄錯誤，不影響門禁。通訊、輪詢、FIFO、資料庫及既有實體不變。

## v0.9.0-beta.1

- 新增動作 `soyal_access.query_history`：依日期、日期區間及人員編號查詢歷史，由新到舊，最多 100 筆，並回傳總筆數。不需要 SQL 整合、資料庫路徑、Helper 或自動化。
- 新增「人員名稱」設定，列出紀錄中刷卡或密碼開門的編號。儲存後立即生效，不會重新連線。
- 最近門禁事件的每筆 `events` 增加 `user_name`，其餘欄位不變。
- 查詢以唯讀方式開啟既有 SQLite，資料表結構、檔案位置、實體 ID、通訊、輪詢及 FIFO 流程不變。
- 控制器時間無效的事件，改以 HA 收到的時間歸入日期。

## v0.8.0

整合 v0.8.0 beta.1 至 beta.9 的功能與修正。Node 01、Node 02 已由使用者完成實機驗收。

- 以 200 ms 目標週期輪詢門禁狀態，維持單一 TCP Session 與安全重連。連線重新驗證後恢復操作。
- 自動同步 FIFO 至 SQLite，保存刷卡、密碼、無效使用者密碼及出門事件。事件先保存、再驗證輪詢、最後刪除。
- 支援單次開門、常開與解除常開。可設定常開超時自動解除，成功的 HA 操作也納入歷史。
- 每個 Gateway 可設定一個站號，範圍 1–254、預設 2。新增與重新設定均使用原生數字輸入框。歷史與常開超時設定依站號區分。
- 相容 Node 01 與 Node 02 的 FIFO 狀態回覆。升級沿用既有整合設定、Node 02 實體識別及歷史資料。

## v0.8.0-beta.9

- 修正 FIFO 延伸 ACK／NACK 相容性，接受最後一個 payload byte 的實機差異（Node 01 為 `0x74`，Node 02 為 `0x73`）。保留其他封包驗證及先保存再刪除流程。

## v0.8.0-beta.8

- 首次安裝與重新設定可指定 Node ID 1–254，預設 2。每個 Host＋Port 維持一條 TCP Session 與單站輪詢。
- 指定站號用於封包、嚴格回覆驗證、FIFO、裝置與實體識別。Node 02 保留原有識別與超時 Store。
- 站號切換需先安全結束原站號的常開工作階段。重載後清理舊實體與裝置，其他站號使用獨立的超時設定與工作階段。
- 歷史 Sensor 按站號篩選並輸出 `node_id`，既有 SQLite schema 及資料完整保留。非 Node 02 的硬體與 FIFO 相容性待實機驗收。

## v0.8.0-beta.7

- 成功 HA 單次開門、常開、解除常開與超時解除統一寫入既有 `access_events`；NACK、未送出、結果不明、取消與設定變更不記錄。
- 以 `PRAGMA table_info` / `ALTER TABLE ADD COLUMN` 相容加入 `source`、`ha_user_id`、`ha_user_name`，保留舊資料及流水號；FIFO 預設來源仍為 `soyal`。
- Entity 操作開始時擷取 HA Context user_id，保存當次使用者名稱；未知來源為 NULL，超時解除為「系統」。歷史與 auth I/O 均位於交易鎖及 busy 之外，失敗僅警告、不重送控制。
- 既有歷史 Sensor 增加來源及操作者欄位，總數包含兩種來源；保留最新 100 筆、Recorder 排除與 invalid_user_pin 相容處理。README 更新原生 Markdown 卡片及驗收步驟。
- 沿用使用者已實機驗收的 beta.6 超時核心；TCP / RS485、200 ms 輪詢、FIFO 刪除、重連安全及既有 Entity 識別不變。beta.7 新功能待使用者實機驗收。

## v0.8.0-beta.6

- Node 02 新增原生 CONFIG Switch「常開超時保護」（預設 ON）與 BOX Number「常開時間上限」（預設 30 min，1–1440）。包含英文及繁體中文翻譯。
- 獨立 timeout manager 由 Hub 管理，每筆 Entry 最多一個絕對期限 timer 與解除 task；重複常開、脈衝操作不延長期限，設定變更依原始常開時間重算。
- 使用 HA Store 保存設定及已確認工作階段；Restart / Reload 恢復原期限，到期離線時等待既有連線與有效輪詢驗證。交易前寫入不確定 journal，避免 crash window 導致錯誤恢復或重播。
- 超時解除沿用原有 Hub 交易鎖、busy 與 Transport 安全檢查。NACK / 結果不明不自動重送；保存失敗提供警告及恢復可用性屬性。
- 既有常開 Switch 新增超時 attributes，不增加每秒倒數、Recorder 寫入、HA Helper、Automation、自訂前端或執行期第三方依賴。
- TCP / RS485、200 ms 輪詢排程、FIFO 優先權、SQLite schema、歷史功能及既有 Entity ID / Unique ID 不變；不包含 HA 開門操作歷史。
- README 補充原生 Tile Card YAML、重啟 / 離線 / 未確認交易限制與實機驗收步驟。實機驗收尚未執行。

## v0.8.0-beta.5

- 新增 FIFO 事件碼 `0x01`：`invalid_user_pin`。
- 歷史讀取時僅將 `event_code=1` 且 `event_type=unknown_event` 正規化為 `invalid_user_pin`；不批次改寫 SQLite。

## v0.8.0-beta.4

- 修正 Home Assistant 2026.9 起 `via_device` 棄用造成整合實體加入失敗的問題；Node 02 改以 Gateway 設備 registry ID 建立父子關聯。
- 最低 Home Assistant 版本提高至 2026.8.0，以使用 `via_device_id`。
- FIFO、TCP、SQLite 與門禁控制功能不變。

## v0.8.0-beta.2

- 修正 0x25／0x37 的 12-byte 狀態回覆驗證，允許即時 I/O 位元組變動，避免解鎖時合法 ACK 造成斷線。
- SQLite 初始化失敗時停用 FIFO，同時維持門禁輪詢；重連後先完成既有輪詢驗證。
- 修正等待有效輪詢期間因 FIFO 排程過期造成的空轉。

## v0.8.0-beta.1

- 在既有單一 Hub／Transport 交易排程加入背景 FIFO 讀取；Node 02 `0x21` 仍以 200 ms 目標週期優先，FIFO 檢查週期為 2 秒。
- 0x25 事件先寫入獨立 SQLite 資料庫並完成 Commit，再等一筆有效 0x21 後送 0x37；SQLite 使用 HA executor，重複事件允許保留。
- FIFO 空佇列不寫資料、不送刪除指令；逾時沿用既有 TCP 關閉與重連。
- 離線測試與模擬效能數據不代表 SOYAL 控制器現場驗收，Gateway 韌體與 RS485 負載仍待實機確認。

## v0.7.2

- 移除手動查詢與最近查詢結果，升級時清理本 Config Entry 的舊實體註冊。
- 主門解鎖輸出使用 HA 狀態翻譯顯示「解鎖中」與「未解鎖」，保留原始狀態與實體識別。
- 保留 200 ms 自動輪詢及原有門禁控制。

## v0.7.1

- 正式版移除 FIFO 背景同步、手動操作、診斷與復原服務，門禁通訊只使用 `0x21`。
- 原地升級保留 Config Entry、Gateway 設定與非 FIFO 實體 ID。清除舊 FIFO 開關設定並移除對應實體註冊。歷史 SQLite 檔案與未決紀錄保持原狀。
- 保留 200 ms I/O 輪詢、TCP 自動重連、主門解鎖輸出、手動查詢及既有門鎖控制。

## v0.7.1-beta.8

- 傳統 `0x25` FIFO 讀取在沒有已知回覆歧義時接受 Node 02 實測的 12-byte 狀態回覆。空佇列 ACK 回到 `idle`，NACK 維持拒絕。
- 保留既有 `0x37`、`pop_uncertain`、SQLite 安全進度與門禁控制規則。
- 已知限制：`0x25` 空佇列 ACK 與 `0x37` 成功 ACK 完全相同。離線注入重複 ACK 已重現跨交易誤配，可能誤報空佇列或移除成功。現場尚未證實會重複轉送 ACK。此預發行版供受控驗收，勿用於無人值守 FIFO 消費。

## v0.7.1-beta.7

- 修正 FIFO 自動同步開關切換後，開關與同步狀態感測器可能不同步的問題。HA 會立即更新開關與 `desired_auto_sync`，並保留安全暫停原因。
- 加入 Gateway 連線及離線時的開關回歸測試，涵蓋 Reload 後的狀態一致性。

## v0.7.1-beta.6

- 修正 HA Reload 後 FIFO 同步狀態感測器可能停在 `unavailable` 的問題。加入 `waiting_for_gateway` ENUM 選項及英文、繁體中文翻譯。
- 增加 HA Reload 回歸測試，確認初始狀態、後續更新與安全暫停屬性可正常發布。

## v0.7.1-beta.5

- 保存 FIFO 自動同步的使用者設定。重啟或 Reload 後，需通訊驗證通過、SQLite 安全狀態為 `safe`，且沒有協定暫停或未決移除，才會恢復。
- 每輪發送前先提交 `in_flight`，安全結束才提交 `safe`。交易中斷或 SQLite 失敗時停止背景同步，門禁控制與輪詢獨立運作。
- 升級後缺少安全基準的資料庫預設 `paused`。管理員確認後可用 `soyal_access.clear_fifo_pause` 建立基準。服務保留 `pop_uncertain`，不發送控制器指令。

## v0.7.1-beta.4

- FIFO 同步收到無法配對的回應時，將暫停原因保存至 SQLite，停止背景 FIFO 查詢及移除。TCP 重連後，200 ms 輪詢與門禁控制可獨立恢復。
- 每次 Home Assistant 重啟或重新載入整合，自動同步都回到 OFF。即使上次暫停寫入失敗，也需要重新手動啟用。
- 管理員可在自動同步關閉時執行 `soyal_access.clear_fifo_pause`。此操作保留未決移除紀錄，也不會發送控制器指令。歸屬不明的 12-byte ACK 仍不解讀為空 FIFO。

## v0.7.1-beta.3

- Node 02 新增「同步並移除單筆 FIFO 事件」。自動同步關閉時，每次操作最多移除一筆，沿用 Stage 8B 的 SQLite 提交、頭部核對與移除回應驗證。
- 既有 FIFO 同步狀態顯示最近一次單筆操作結果。遇到未決移除時，按鈕拒絕再次消費。

## v0.7.1-beta.2

- Stage 8B 驗收版。新增 Node 02 FIFO 自動同步，首次安裝預設關閉。
- 移除 FIFO 頭部前先提交事件與移除意圖至本機 SQLite，再核對控制器目前的頭部。只有符合格式的 ACK 才確認移除。
- 移除結果未明時不重送。重新觀察到同一個不同頭部兩次後，才記錄 FIFO 已前進的證據。首次實機驗收流程見 README。

## v0.7.1-beta.1

- 重新發布 Stage 8A，無功能變更。SQLite Schema、通訊、輪詢與門禁控制沿用 beta.10。
- 預發行版每個版本使用 beta.1～beta.9。beta.9 之後遞增 Patch，從 beta.1 開始。Git Tag 使用 v 前綴，manifest 不加前綴。發布後核對 GitHub Releases API 的排序，HACS 更新提示由現場 HA 驗證。

## v0.7.0-beta.10

- Stage 8A 驗收版。手動讀到的有效 FIFO 事件提交到各 Config Entry 的本機 SQLite。
- 相同 Entry、Node、原始封包 SHA-256 合併為同一筆觀察，累計讀取次數。FIFO 讀取結果另顯示 `saved`、`already_saved` 或 `error`。
- 本版沒有自動同步或 FIFO 移除。SQLite 路徑與停機備份、還原步驟見 README。

## v0.7.0-beta.9

- Stage 7 現場驗收版。新增 Node 02 FIFO 最舊事件手動讀取、事件解析與 FIFO 查詢結果感測器。
- `0x25` 只讀取最舊事件，不移除 FIFO 紀錄。空 FIFO ACK 格式尚待實機驗證。
- 此版本不提供即時刷卡事件串流。包含 Stage 5 通訊復原與 Stage 6 主門解鎖輸出。

## v0.7.0-beta.8

- Stage 6 現場驗收版。新增 Node 02「主門解鎖輸出」，取自既有 200 ms 輪詢 I/O 回應的 Bit 6。
- 首次有效輪詢前或離線時顯示 Unavailable。控制回應與常開命令狀態不會直接改變感測器。
- 通過 92 項離線測試、39 項協定子測試、Ruff 及 hassfest。

## v0.7.0-beta.7

- Stage 5 通訊復原修正版。新 TCP 連線完成靜默觀察與兩筆連續有效輪詢後，自動恢復手動控制。

## v0.7.0-beta.6

- Stage 5 現場驗收版，從測試分支發布。
- Node 02 每 200 ms 排定一次唯讀輪詢，新增獨立在線指示。
- 門鎖控制優先於尚未送出的輪詢。TCP 斷線會退避重連，未決交易保留本次 HA 程序的控制封鎖。
- 已通過離線模擬測試，現場驗收時請維持單一 RS485 發送端。

## v0.7.0-beta.5

- 新增 Node 02 常開／解除常開，沿用舊版開關的 Unique ID。
- 四種操作共用單筆交易與相同 TCP Session。控制接受匹配的 I/O 或 ACK，NACK 回報拒絕。
- 開關記錄最後成功命令。載入後從 Unknown 開始，未決命令清除狀態。

## v0.7.0-beta.4

- 移除查詢與脈衝開門的額外管理員確認流程。TCP 正常且沒有交易時可直接操作。
- 保留單筆交易、回應驗證與不明結果時關閉 Session。控制命令不自動重送。
- 舊版 uncertain 紀錄保持原樣，不再控制新版按鈕，也不宣稱 Gateway 舊回應已排空。

## v0.7.0-beta.3

- 新增 Node 02 脈衝開門與獨立的管理員確認。舊版未決封鎖維持有效。
- 查詢與開門共用單一在途交易。逾時或未決回應關閉 Session，避免舊回應被下一筆控制接收。
- 驗證匹配的 I/O、ACK 和 NACK。實體門鎖動作仍由現場驗收。

## v0.7.0-beta.2

- 新增 Node 02 手動唯讀 I/O 查詢，預設停用，須由管理員確認現場排空。
- 顯示查詢結果、最近成功時間及交易耗時；不明回應或逾時後關閉連線並停止發送。
- 沿用 Gateway TCP 狀態及既有設定。門鎖控制、輪詢與事件功能仍未提供。

## v0.7.0-beta.1

- Stage 0 + Stage 1 TCP-only 預發行版，包含 HACS、Host／Port 設定與單一 Gateway TCP 狀態感測器。
- 載入後建立 TCP，遠端關閉時更新狀態；重載、卸載和 HA 停止會釋放連線。
- 本版尚未提供門鎖控制、站號輪詢或事件同步。既有設定、Entity Registry、SQLite 與安全封鎖紀錄均保留。

## v0.6.0-beta.1

- 拆分 Hub、Transport、Coordinator 和 Control，沿用 SOYAL 封包與單一持續 TCP Session。
- 控制依序執行，背景健康輪詢遇到控制等待時讓出。卸載和 HA 停止時收回背景工作與連線。
- 保留設定、裝置與實體識別、SQLite 及未決紀錄相容性。正式事件預覽與刪除維持停用。

## v0.5.1-beta.3

- 暫停正式環境 Node 02 的 0x25 事件預覽。
- 診斷區分唯讀及控制的未決交易，保留舊版來源不明的封鎖。
- 管理員可暫停 Gateway，查核持久化狀態與現場排空證據後，解除指定站號的封鎖。現場復原仍待驗收。

## v0.5.1-beta.2

- Node 02 事件預覽預設停用，需明確啟用一次。每次預設 1 筆、上限 5 次，重載不自動重啟。
- 相同 FIFO 頭只保存一次，重複即停止。區分保存、重複、未驗證空佇列 ACK、NACK、檢查點不符及查詢失敗。
- 背景查詢僅針對 Node 02，維持長連線與 15 秒健康監控。保留未決控制與可能混淆的遲到回應封鎖。
- 提供 Node 02 現場步驟與匿名化診斷回傳清單。完整即時 FIFO 同步仍待實機驗收。

## v0.5.1-beta.1

- SessionClient 開放唯讀 0x25，Node 02 每筆完成後等待 500 ms 再讀最舊事件。控制等候時略過背景輪詢。
- 最舊事件保存至 SQLite，同一檢查點重讀不重複保存。未知 ACK、FIFO 不一致及錯誤停止事件工作，0x37 維持禁止。
- 健康查詢正常成功時移除持久化未決記號寫入，結果未知仍保留安全封鎖。正常健康時間更新保留於 Manager，僅在線狀態改變時發布。
- 下載診斷提供事件工作狀態、重複佇列頭次數、TCP 交易筆數與累積耗時。
- 真實空佇列格式、既有總事件數、500 ms 的現場 RS485 負載仍待驗收。

## v0.5.0-beta.1

- Gateway 使用共用持續 TCP Session，背景接收與單一在途交易排程，閒置斷線可偵測，監控週期重新連線。
- 控制停用時仍每站每輪讀取一次 0x21/00 00。每輪之間等待 15 秒，實際輪距含交易耗時。
- 監控與控制共用來源配對及持久化未決保護。監控回應可能與控制回應同格式，逾時後保留站別封鎖，重連僅恢復 TCP。
- 常開狀態仍為 Unknown。現有證據僅驗證 Hosting 回應的輸出位元，I/O Relay 定義與門磁仍待實機確認。
- 長連線經 loopback 驗證，現場 Gateway 相容性待驗收。

## v0.4.0-beta.2

- 使用 HA 原生布林選擇器設定門鎖控制，提交值須為真正的布林值。整合以儲存的 `true` 啟用控制，缺值或型別不符時維持停用。
- 「最近控制結果」和下載診斷可查看 `control_block_reason`，區分設定停用、未決交易和儲存錯誤。保留既有站號封鎖、Entity Registry 與 SQLite 資料。
- 新增從 HA 前端 HTTP 流程啟用、停用及再次啟用雙站控制的回歸測試，並以本機 TCP 模擬驗證雙站指令。
- 此版為預發佈。仍須在目標 HA 主機與現場 Gateway 完成驗收。

## v0.4.0-beta.1

- 修復 Config Flow 表單序列化錯誤。使用 HA 可序列化的區間驗證，維持逾時與重連冷卻的有效範圍並拒絕非有限數值。
- 首次將 HA UI Config Flow 打包至 GitHub。舊版 `0.1.1` 預覽套件缺少 `config_flow` 宣告及處理器。新增 HA 前端 HTTP 端點的新增、重複偵測、重新設定及卸載再載入回歸測試。
- 補充手動更新與故障診斷指引。升級需完整替換整合程式目錄並重啟 HA Core。
- 包含雙站控制、通訊與未決狀態、SQLite 事件保存、管理員人員對照與歷史查詢，以及最新保存事件摘要。
- 此版為預發佈。目標 HA 主機與現場 Gateway 的實機驗收仍待完成。事件 FIFO 僅在 loopback 模擬啟用。
