# Batch 19｜料理五星偏好記錄

## 範圍與資料設計

| 項目 | 本批 |
|---|---|
| 料理完成確認 UI-011 | 選填 1～5 顆星；未評價可完成 |
| 料理日記 UI-021 | 顯示每次料理的完成時間、已儲存星級；可改星級或選未評價後儲存 |
| DB | 33 業務表不變；原 cooking_history 新增 rating SMALLINT NULL CHECK(rating BETWEEN 1 AND 5) |
| Alembic | 0002 → 0003；原有紀錄 rating=NULL，保留食譜、會員、庫存、重送指紋及完成結果 |
| API | 保留 60 支；新增 API-061 PUT /recipes/history/{cooking_id}/rating |
| 偏好語意 | 對「單次完成之料理」評價，非對所有同名料理永久覆蓋；同一道食譜可有多筆評價，日後可依會員聚合 |

完成料理時，rating 可省略、null 或整數 1～5。0、6、布林、分數及字串無效。
完成與扣庫存及初始評價同一交易，原 UUID 安全重送；省略或 null 時維持 Batch18 舊重送雜湊。評價修改走 API-061，不會重複扣庫存、不改先前完成請求結果。
PUT 本次料理 ID（非食譜 ID）與目前登入會員核對；其他會員回 404，管理員無會員權限。重複 PUT 安全。rating 必填，null 取消；不以 0 代表未評價。
API-039 歷史回應保留食譜欄位，新增 cooking_id、rating、cooked_at；API-038 成功回應保持舊版。
最新 Swagger /docs、/openapi.json 及 /openapi-batch19.yaml；/openapi.yaml、/openapi-v1.3.6.yaml 保留歷史契約。

本批不增加任意手動食譜建檔功能；星級放在既有「料理完成確認」與「料理日記」。不修改 Batch03 LoRA、訓練、模型請求或排名；不將評價傳送外部模型。下一批個人化排名前仍應保留過敏、廚具、有效庫存、分類及缺料條件作硬限制。保留 Batch18.1 公制重量／容量換算與採買比價。未修改依賴鎖定、.env.example、Vite proxy、原 schema/seed、連線埠。

## Windows：由 Batch18 或 Batch18.1 原地升級

**不要在未驗收且正在使用的環境直接覆蓋來源。** 先停止前端 Vite、FastAPI Uvicorn（對應終端 Ctrl+C）；保留 Docker PostgreSQL，Batch03 模型可保持運行。勿使用 docker compose down -v，不重置 PostgreSQL，不重新 seed。下方依目前本機既有容器 freshchef-batch17-postgres-1、資料庫 freshchef_batch17、角色 freshchef_app、外部 port 5435 設計；與你實際環境不符請先停止。

### 1. 驗證 DB 與備份舊版本（在原專案根目錄）

```powershell
cd "$HOME\Documents\期末文件\FreshChef_AI_V1.3.6_Modern"
uv run --no-sync python -c "from backend.db import database_url; u=database_url(); assert (u.host,u.port,u.database,u.username)==('127.0.0.1',5435,'freshchef_batch17','freshchef_app'); print('PASS: Batch17 local DB target')"
uv run --no-sync alembic current
```

原 Batch18/18.1 預期 0002 (head)，不是新 DB。確認舊版容器已啟動且連線成功。請逐項執行並確認成功，失敗即停止。以下 pg_dump 產生含會員資料之私人備份，只存本機 .local-data，不上傳 GitHub。

```powershell
$stamp = Get-Date -Format yyyyMMdd-HHmmss
$container = "freshchef-batch17-postgres-1"
$dump = "batch19-before-$stamp.dump"
docker exec $container pg_dump -U freshchef_app -d freshchef_batch17 -Fc -f "/tmp/$dump"
if ($LASTEXITCODE -ne 0) { throw "DB backup failed" }
docker exec $container pg_restore -l "/tmp/$dump" | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Backup verification failed" }
docker cp "${container}:/tmp/$dump" ".local-data/$dump"
if ($LASTEXITCODE -ne 0) { throw "Backup copy failed" }
Get-Item ".local-data/$dump"
Get-FileHash ".local-data/$dump" -Algorithm SHA256
```

備份列表可讀不代表已驗證完整還原；必要時在隔離 DB 驗證還原。勿刪除備份。此手動備份不含本機頭像或模型，但本批更新不碰這些目錄。也可另行備份 .env、.local-data/adapter 和 instance/avatars；不得把 token 分享或提交。

### 2. 解壓、預檢與來源更新

將本批 ZIP 放在 Downloads。原專案保留原位置。

```powershell
$zip = "$HOME\Downloads\FreshChef_AI_V1.3.6_Modern_Batch19_LLM_Batch03.zip"
Test-Path $zip
$stage = Join-Path "$HOME\Downloads" ("FreshChef_Batch19_Source_" + (Get-Date -Format yyyyMMdd-HHmmss))
Expand-Archive -LiteralPath $zip -DestinationPath $stage
$source = Join-Path $stage "FreshChef_AI_V1.3.6_Modern"
uv run --no-sync python "$source\scripts\apply_batch19_update.py" --target (Get-Location).Path
```

預設唯讀；PASS 才繼續。更新器支援原 Batch18 或 Batch18.1，保留 local .env、模型、Vite proxy、DB；發現待改動檔案與已知版本不同時拒絕覆蓋。

```powershell
uv run --no-sync python "$source\scripts\apply_batch19_update.py" --target (Get-Location).Path --apply
uv run --no-sync python scripts/check_frontend.py
uv run --no-sync python scripts/check_structure.py
```

確認更新 PASS 及 .local-data/batch19-backup-* 保留。

### 3. 升級原有 DB（有備份才執行）

```powershell
uv run --no-sync python -c "from backend.db import database_url; u=database_url(); assert (u.host,u.port,u.database,u.username)==('127.0.0.1',5435,'freshchef_batch17','freshchef_app'); print('PASS: Batch17 local DB target')"
uv run --no-sync alembic current
uv run --no-sync alembic upgrade head
uv run --no-sync alembic current
uv run --no-sync python scripts/check_db.py
```

預期 0003 (head)，33 業務表，星級欄位檢查 PASS。若任一步失敗，不重啟新後端、不嘗試手動刪欄或竄改 revision。升級後舊版 backend readiness 只接受 0002，不直接回切舊程式；若需完整復原，以升級前備份在隔離 DB 還原並檢查後再切換。

### 4. 啟動與人工驗收

- 原 LLM（如已關閉）：`& .\.local-data\batch03-venv\Scripts\python.exe -m batch03_runtime.serve --adapter .local-data/batch03/adapter --device cpu`（8010）。
- 確認 LLM health：`Invoke-RestMethod http://127.0.0.1:8010/health`
- FastAPI：`uv run --no-sync uvicorn backend.main:app --host 127.0.0.1 --port 8002`
- API health：`Invoke-RestMethod http://127.0.0.1:8002/api/v1/health`
- 新終端：`cd frontend`、`npm.cmd run build`、`npm.cmd run dev`（保留既有 5174）。
- 開啟 http://127.0.0.1:5174/，Ctrl+F5。側欄顯示 Batch 19。
- 採買：勾選舊牛番茄 520g＋521g → 1041 克；若原合成 seed 仍在，最低完整展示估價大全聯 NT$179.40，非真實售價。
- 料理：用符合條件之測試食材推薦，確認實際使用，選 5 星完成；日記顯示 5/5，改 3 星及重新整理驗證，選「未評價」再儲存取消。原庫存只依完成確認異動一次；改星與取消均不扣庫存。
- 其他會員無法讀取或更新該料理。原日記顯示「尚未評價」。仍需實機驗證本機模型與本機 DB，不以測試替身充當真實模型。
- GitHub 請在原 Git clone 建立下一支功能分支，待本機驗收、review 及 CI 通過後再合併，切勿把本機 .env、dump、模型、venv 加入 git。Batch19 升級包本身未推送。

## 開發環境已執行測試

- TypeScript/Vite production build：PASS。
- 前端 35 組驗證及架構 5/5：PASS。
- PostgreSQL 16.16 隔離測試：真實基線 0002→0003，原有料理紀錄保留且 rating=NULL；33 表、資料庫 CHECK 約束通過。
- pytest/JUnit：361 passed、0 skipped、0 failures、184 subtests passed（10 項真實 PostgreSQL 測試，2 個既有依賴警告）。新增測試涵蓋非法評價、跨會員 404、同食譜兩次評價獨立、完成 UUID 重送、資料庫 CHECK 限制、取消及不重扣庫存。
- Chromium E2E：fixture 15/15 PASS；真實 FastAPI＋PostgreSQL 15/15 PASS（AI 與營養來源以測試替身代替）。
- 不含真實模型推論、Windows 實機、Docker 容器完整部署/還原、GitHub Actions；以上仍待驗收。

## 備份工具及後續維護

Batch19 的 backup_restore.py 版本門檻更新至 0003；舊 0002 備份須使用原 Batch18/18.1 工具和隔離還原，再升級至 0003。不可用新版強制跳過舊備份檢查。原 SHA256 發行清單保留歷史文件；本批更新器只驗證、覆蓋白名單、記錄備份，不執行 Alembic。正式部署前須由負責人確認資料備份、CI、後端及前端版本協調。
