# Batch 18｜採買清單 × 賣場比價（V1.3.6 Modern）

## 功能
- UI-012：每筆採買項目獨立「比價」勾選框，另有全選目前顯示、清除選取、已選項目數及批次比價。待買及已買均可選；勾選跨篩選保留，刪除後重新讀取清除無效選項，登出或重整瀏覽器清除。原「標記已買」、編輯、單品比價與刪除保持原操作。選擇比價不等於已買、不增減庫存。
- UI-013：批次比價以全聯、家樂福、愛買、大全聯、好市多為獨立區塊；使用者可看到需求、整包數、包價、各品項小計及各來源總額；手動查詢仍可單品搜尋或指定賣場，結果也依賣場分組。
- UI-014：單品詳情仍可改數量和單位、查營養，估價結果在各來源中依賣場呈現。
- 同名、同單位的選取項目先合併數量再整包進位，精度沿用千分位數量及分（BigInt）。同名不同單位不合併，不做單位換算。每賣場每來源選該需求最低可估價報價；相同總額優先有貨。觀測缺貨與非 TWD 排除，未知供貨仍可估價但有明確提醒。
- 「最低完整估價」僅比較同來源類型中所有需求均有可估價報價的店，平手皆標示；缺料不列入最低完整估價，部分估價顯示覆蓋項數，無報價不當 0 元。展示與有來源觀測報價分開，無法保證即時售價或實際供貨。
- 批次模式為本頁記憶體的需求快照，重新讀取報價不修改需求；若採買需求變更，返回採買清單重新勾選後再進入。以既有公開 GET /api/v1/shopping/prices 讀完整報價（不附會員憑證或清單名稱/ID），不新增 API、不新增資料庫欄位或資料表、不更動推薦模型。前端網站與資料庫均沿用原架構。價格資料仍是資料庫所載展示或既有有來源報價，未新增爬蟲。
- 料理五顆星偏好功能不是本批內容，留待 Batch 19 另訂資料庫、API 與推薦策略。

## Windows 原地升級（原 Batch17 已經正常運作）
先停止原本執行的 Vite（終端按 Ctrl+C）。使用下載的完整 Batch18 ZIP，解壓縮到**不同的資料夾**，勿直接覆蓋原目錄或 .env。假設 ZIP 位於 Downloads：

```powershell
Set-Location "C:\Users\student\Documents\期末文件\FreshChef_AI_V1.3.6_Modern"
$zip = "$HOME\Downloads\FreshChef_AI_V1.3.6_Modern_Batch18_LLM_Batch03.zip"
$stage = Join-Path $HOME ("Downloads\FreshChef_Batch18_Source_" + (Get-Date -Format yyyyMMdd-HHmmss))
Expand-Archive -LiteralPath $zip -DestinationPath $stage
$source = Join-Path $stage "FreshChef_AI_V1.3.6_Modern"
uv run --no-sync python "$source\scripts\apply_batch18_update.py" --target (Get-Location).Path
```

等預檢顯示 PASS 後，再執行：

```powershell
uv run --no-sync python "$source\scripts\apply_batch18_update.py" --target (Get-Location).Path --apply
```

更新工具只會更換本批變更的來源檔並備份被替換的舊檔至 .local-data/batch18-backup-*，若碰到與原 Batch17 不同且不等於新版本的檔案，停止而不覆寫。本機 .env、模型、DB volume、.venv、node_modules 及 frontend/vite.config.ts 完全不碰。乾淨 ZIP 完整 SHA256 已驗證，本機若原本就自訂了 vite.config.ts（例如 8002/5174），原地升級後完整 manifest 可能仍因自訂檔案不符；不要為了通過雜湊而改回目前正確連接埠。

重新啟動現有服務（如果之前未停止，不必重複啟動），各服務用獨立終端：

```powershell
docker start freshchef-batch17-postgres-1
```

```powershell
& .\.local-data\batch03-venv\Scripts\python.exe -m batch03_runtime.serve --adapter .local-data/batch03/adapter --device cpu
```

```powershell
uv run --locked uvicorn backend.main:app --host 127.0.0.1 --port 8002
```

```powershell
cd frontend
npm.cmd run dev
```

以上連接埠採用使用者先前的本機設定（前台 5174、API 8002、模型 8010、PostgreSQL 5435）；不需要另外下載、重訓模型，也不需要重新建立資料庫。如果後端已開著但此批未改後端，不必重新啟動。

驗收從 http://127.0.0.1:5174/ 登入，採買清單新增「牛番茄」250 克及 251 克，勾選後按「比價已選項目（2）」。若保留原合成報價，應有 501 克合併需求，全聯 500 克一包 NT$65，需 2 包 NT$130。新增一個無同名報價的食材並勾選，應變部分估價且不能取得最低完整估價。再返回採買清單確認狀態不變。額外確認前後台帳密未重設及 AI 推薦仍可用。

## GitHub
原分支 feature/batch17-llm-batch03 已存在且通過前批 CI；本批未替使用者上傳或合併。完成本機驗收後，切到乾淨 GitHub clone，建議從原分支開 feature/batch18-shopping-market，再從本 ZIP 套用相同更新程序。只 stage manifest 所列的來源，永遠不要提交 .env、.local-data、模型權重、資料庫、憑證或備份。先讓 CI 七項工作全綠再決定是否合併 main。四碼密碼屬前批展示設定，不建議真實公開環境。

## 驗收指令
```powershell
uv run --locked python scripts/check_frontend.py
uv run --locked python scripts/check_structure.py
cd frontend
npm.cmd ci --no-audit --no-fund
npm.cmd run build
cd ..
```

完整 fixture 與 PostgreSQL browser E2E 仍共用 15 項，其中 E2E-10 已加入 Batch18 操作。PostgreSQL E2E 只能在既有隔離測試環境進行，不能用正式 DB。CI / 真實模型分開驗收。下方實際測試證據依本批交付環境記錄。

## 本批測試紀錄（2026-12-18）
| 項目 | 結果 |
| --- | --- |
| 原始 Batch17 ZIP 驗證 | 290 個來源 SHA256 正確 |
| 鎖定前端依賴安裝、TypeScript 與 Vite production build | PASS |
| check_frontend.py 離線邏輯（含三項 Batch18 檢查） | 33 組 PASS |
| check_structure.py | 5/5 PASS，60 API、33 張表（靜態） |
| pytest（未開啟 PostgreSQL） | 329 passed、10 PG skipped、184 subtests passed（1 個既有套件棄用警告） |
| 真實 Chromium 158 fixture browser E2E | 15/15 PASS，含 E2E-10 批次比價、篩選選取保留、清除、整包總額、部分估價、未異動清單/庫存、390px 寬度 |
| PostgreSQL browser E2E、10 PG 測試 | 本交付環境未執行；請用隔離資料庫或 GitHub CI 驗收 |
| 真實 Batch03 LLM 權重推論 | 本交付環境未執行；模型/後端源碼未修改，請在既有本機推論服務驗收 |

fixture 的 Chromium 是真實瀏覽器；HTTP/AI/營養及價格資料仍是合成測試資料，不等同真實 PostgreSQL 或供應商即時資料。正式 Playwright 指定瀏覽器的 CDN 在交付環境受限，驗收改用可用的獨立 Chromium 158 headless 執行，未變更專案鎖檔。

額外驗收：Batch03 ranking 單元測試 8/8 PASS（模型替身）；更新工具使用原 Batch17 解壓副本實測預檢、備份、更新雜湊、重複執行無變更以及本地客製檔案衝突拒絕；合成 .env、客製 Vite 設定與模型目錄 sentinel 的 SHA256 前後一致。乾淨交付版包含 292 個來源檔案及 SHA256 manifest。
