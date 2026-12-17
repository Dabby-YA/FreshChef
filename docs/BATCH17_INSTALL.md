# Batch 17｜Windows VS Code 安裝、升級、部署與回復

> 2026-12-16 密碼長度修訂：會員及管理員 4～128 字元；此修訂不需要新的 migration。詳見 [密碼修訂與部署](BATCH17_PASSWORD4.md)。歷史文件的 8/12 字元為當時規則；真實公開環境仍應使用長密碼。

## A. 安全準備
需 Docker Desktop、Git、uv、Python 3.12、Node.js 22（至少 22.13）。解壓 ZIP 至獨立新資料夾，VS Code → 檔案 → 開啟資料夾，選含 backend、frontend、compose.yaml 的 FreshChef_AI_V1.3.6_Modern。不要把舊版刪除，也不要直接覆蓋正式 GitHub main。若使用已存在的 PostgreSQL，先備份（使用 Batch 16 備份工具或平台核准的完整 DB 備份/還原流程），保留 .env、頭像目錄、pg_data。正式 Neon DB 僅由負責人在測試 clone 驗證後升級；本機 .env 必須指向隔離本機 DB。

## B. 本機 PowerShell（新 DB 或已備份的開發 DB）
```powershell
uv --version
node -v
npm.cmd -v
docker compose version
uv sync --locked
```
首次安裝複製 .env.example 為 .env（已有 .env 時不要覆蓋）。設定 POSTGRES_PASSWORD、JWT_SECRET_KEY 等；沿用既有 volume 時帳密必須和原資料庫相同。開發本機 host 127.0.0.1、外部 port 5433、容器 port 5432。要全新隔離測試，可設定另一個 Compose project name 和未占用的 port。JWT secret 用 uv run --locked python -c "import secrets; print(secrets.token_hex(32))" 生成，請勿貼到對話或提交 Git。AI 預設關閉。

```powershell
docker compose up -d
docker compose ps
uv run --locked alembic current
uv run --locked alembic upgrade head
uv run --locked python scripts/check_db.py
```
等待資料庫 healthy。預期 0002、33 業務表、各 12 筆分類。首次才執行 `uv run --locked python scripts/seed.py`（合成展示價格）、`uv run --locked python scripts/create_admin.py`（不要用 demo/demo 或重複帳號）；遷移既有 DB 不需重新 seed，不會重設原帳號。

終端機 1（根目錄）：
```powershell
uv run --locked uvicorn backend.main:app --host 127.0.0.1 --port 8000
```
終端機 2（根目錄）：
```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```
前台 http://127.0.0.1:5173/，後台 http://127.0.0.1:5173/admin.html，Swagger http://127.0.0.1:8000/docs。原 YAML /openapi.yaml、新版 /openapi-v1.3.6.yaml。不要關掉啟動的終端機。npm.ps1 被禁止時使用 npm.cmd，不需改 PowerShell 執行原則。

若使用全 Docker 方案（不要同時佔用相同 port）：
```powershell
docker compose -f compose.yaml -f compose.full.yaml up -d --build
docker compose -f compose.yaml -f compose.full.yaml ps
```
前台 5173；同源 Swagger 5173/docs。保留原 project name/volumes，切勿 down -v。

## C. AI 真實驗收
取得團隊同意可使用的文字模型與 API key 後，依供應商文件設定後端 .env 的 AI_ENABLED=1、AI_BASE_URL、AI_TEXT_MODEL、AI_API_KEY（其他參數保留原配置，並確認隱私和費用），重啟 API。會員登入 → 有效食材及擁有廚具 → 智慧推薦 → 選菜系及烹調方式 → 同意 AI 資料處理 → 推薦。沒有設定 AI 時回 503 是預期，不是資料庫錯誤。詳情及日記會顯示分類。

## D. 團隊 GitHub / Pages
1. 從 GitHub 原 main clone/pull 在既有 repository 根目錄，建立 `git switch -c feature/batch17-v1.3.6`。備份本機及雲端設定。
2. 比較本 ZIP 內容，將專案根目錄的檔案合併進 branch，不要把整個 ZIP 或另一層資料夾提交。不要覆蓋團隊本來已另外更新的檔案而不審查。
3. `git status --short`、`git diff`，特別確認 .env、密碼、AI key、.venv、node_modules、dist 與備份未列入。
4. 執行 BATCH17_ACCEPTANCE 自動化驗收。GitHub PR 先過 CI，負責人 review 後合併。保留 Node.js 22、Python 3.12、既有 VITE_API_ORIGIN 和 CORS 環境變數。
5. 若需線上部署，先將 backend image 用本批版在 staging DB 驗收，確認 /api/v1/health version 1.3.6、revision 0002、會員及食譜資料保留，經負責人批准後才以既有 deploy/cloud.Dockerfile 部署正式後端，再手動 Run workflow FreshChef Pages（main）。不要把正式 DB 連線值寫入 Vite 前端。雲端 startup 自動 migration，故合併至自動部署分支本身可能觸發 DB 升級，先確認部署觸發設定。

## E. 回復
- 本批 0002 僅新增表，為避免刪除新分類不實作自動 downgrade。不要手動改 alembic_version 或 drop table。
- 須回到 1.3.5 時：停止寫入，先另備份現有 1.3.6 DB。用升級前的 1.3.5 備份還原到**隔離新 DB**，確認資料與 Batch 16 health 再切換後端/前端。1.3.6 升級後的新資料不會自動出現在舊備份；保留兩份資料庫並依需要規劃資料移轉。
- Batch 17 的 backup_restore.py 僅接受 revision 0002 的完整備份；舊 0001 備份須用 Batch 16 工具還原後再升級。舊程式的 readiness 檢查要求 revision 0001，不要直接在已升級 DB 啟動舊版。
