# Batch 17 × FreshChef LLM Batch 03｜本機排名模型整合試驗

## 範圍（2026-12-17）
基準：V1.3.6 Modern Batch17 Password4；保留前後台密碼 4～128 字元、60 支 API、33 張業務表、Alembic 0002。不重設帳密、不改資料庫結構。Batch03 是 Qwen/Qwen2.5-1.5B-Instruct 的 LoRA adapter，輸出候選 ID 或 no_match，而非完整食譜。此版有 10 個未經人工食安審查的合成示範食譜，後端先篩選條件，再請模型選擇，回傳原本的食譜 API 結構；再取得最新資料複核後才保存。宣告過敏者本試驗不推薦，沒有候選就回空清單，不假造模型成功。推薦不扣庫存。不是正式食安產品。週晚餐、圖像辨識 VLM、偏好記憶尚未接此模型。
僅允許本機既有 Batch17 隔離資料庫 127.0.0.1:5435/freshchef_batch17/freshchef_app。推論只綁定 127.0.0.1:8010；此整合尚不支援容器內模型、公開 GitHub Pages 連推論服務或正式 Neon。不要對外開放。

## Windows 安裝（獨立新資料夾）
1. 關閉舊版前端與後端（Ctrl+C），保留舊資料夾、資料庫、原 .env、頭像。把新版 ZIP 解壓到另一個新路徑，VS Code 開啟新版專案根目錄（含 compose.yaml）。勿覆蓋 main。若要沿用測試資料，先依 Batch16 備份規則備份。
2. 在新資料夾執行以下指令；原 .env 只在確認是隔離本機 DB 時才複製過來，密碼勿貼到對話。不要重新 seed 或使用 down -v。保留原頭像資料夾的本機備份。

```powershell
$env:PYTHONUTF8 = "1"
uv sync --locked
uv run --locked python scripts/check_release_manifest.py
uv run --locked python -m unittest discover -s tests -p test_batch03_ranking.py -v
```

3. 將既有 Batch17 的 .env 複製到新版根目錄（或依 .env.example 配置）；確認原 postgres 容器可以啟動，且連線為下列目標。不要改用正式 DB。新終端不要沿用 PG/E2E 測試環境變數。

```powershell
docker start freshchef-batch17-postgres-1
uv run --locked python -c "from backend.db import database_url; u=database_url(); print(u.host,u.port,u.database,u.username); assert (u.host,u.port,u.database,u.username)==('127.0.0.1',5435,'freshchef_batch17','freshchef_app')"
uv run --locked alembic current
uv run --locked python scripts/check_db.py
```

預期 0002 (head)，33 張業務表及各 12 種分類。已有 migration 者不需升級。若連線或版本不符，停止並檢查，勿在未知 DB 上操作。

4. 原模型下載檔 batch03_pilot_v1_complete_results.zip 放在 Downloads（若實際路徑不同，修改該行）。將它解壓到被 Git 忽略的 .local-data。輪次成果包含 adapter，這不是完整基礎模型。

```powershell
New-Item -ItemType Directory -Force .local-data | Out-Null
Expand-Archive -LiteralPath "$HOME\Downloads\batch03_pilot_v1_complete_results.zip" -DestinationPath ".local-data\batch03"
uv run --locked python -m batch03_runtime.serve --adapter .local-data/batch03/adapter --verify-only
```

預期 PASS: Batch03 adapter and tokenizer SHA256。避免重複解壓覆蓋既有 adapter。

5. 產生新的 64 位十六進位 token，只留在本機 .env。使用 code .env 編輯。既有 AI 設定保留；本次 AI_ENABLED=0 停用外部服務，但 Batch03 透過自己的設定啟用。若日後切回外部，AI_TIMEOUT_SECONDS 必須為 1～120；180 不合法。

```powershell
uv run --locked python -c "import secrets; print(secrets.token_hex(32))"
code .env
```

```dotenv
AI_RECIPE_PROVIDER=batch03
BATCH03_DEMO_ENABLED=1
BATCH03_API_TOKEN=替換為剛產生的64位十六進位字串
BATCH03_TIMEOUT_SECONDS=90
AI_ENABLED=0
AI_TIMEOUT_SECONDS=90
```

6. 建立獨立推論環境，不修改專案 uv.lock，亦不覆蓋 .venv。以 CPU 模式先試（需數 GB RAM 與儲存空間，可能明顯慢）。PyTorch 使用適合你的 Windows CPU/GPU 版本；下列先安裝 torch，再安裝訓練紀錄所載的套件。首次載入會下載 Qwen 基礎模型，需可連線 Hugging Face；本機推論沒有 OpenRouter 請求。若套件安裝、下載或 GPU 相容性有錯，先停，不要改專案主環境。訓練時用 T4 NF4，這裡 CPU float32 / CUDA float16，尚未重跑同一批模型指標。

```powershell
uv venv --python 3.12 .local-data/batch03-venv
uv pip install --python .local-data/batch03-venv/Scripts/python.exe torch
uv pip install --python .local-data/batch03-venv/Scripts/python.exe -r requirements-batch03.txt
uv pip check --python .local-data/batch03-venv/Scripts/python.exe
& .\.local-data\batch03-venv\Scripts\python.exe -m batch03_runtime.serve --adapter .local-data/batch03/adapter --device cpu
```

模型啟動終端保留。在另一個終端執行：
```powershell
Invoke-RestMethod http://127.0.0.1:8010/health
```
預期 status=ok，model=freshchef-llm-batch03。這只證明已載入，不代表推論驗收。

7. 新版 ZIP 保留原 Vite 8000 / 5173 設定。用 `code frontend/vite.config.ts` 將兩個 proxy URL 改為 8002，server port 改 5174（preview 可保留4173）。這是本機修改，來源 SHA256 檢查可能只因此一檔變更；勿重寫 manifest 來掩蓋。後端和前端各開一個新終端：

```powershell
uv run --locked uvicorn backend.main:app --host 127.0.0.1 --port 8002
```

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

開前台 http://127.0.0.1:5174/ 或 Swagger http://127.0.0.1:8002/docs。用專用展示帳號（非真人家庭資料）登入，持有炒鍋，新增有效的番茄、雞蛋、食用油、鹽（測試資料）；選台式/炒/簡單，1 人、推薦 1 筆、允許缺料，先不設過敏。檢查模型回 200/nonempty 時 ID 對應、食譜標籤、示範警告、推薦不扣庫存；合法但不符合可回 200/[]，不等於成功推薦。再驗收缺廚具、無符合菜系、過敏時空清單，模型停止時符合候選的請求應回 503。利用資料庫只讀查詢確認 recommendation 記錄的 model 與 prompt_version；不要貼真實帳密。若 CPU 太慢先只請求 1 筆。最多多次選擇，因此請求可能超過前端時間限制；不可宣稱 T4 時間就是本機時間。

## 切回既有方式
停止模型服務，將 .env 的 AI_RECIPE_PROVIDER=external、BATCH03_DEMO_ENABLED=0；若要使用 OpenRouter，另有 AI_ENABLED=1 和有效模型、key、1～120 秒 timeout；重啟 FastAPI。原 schema 及帳密不變，已存試驗食譜不自動刪除。不使用真正的資料回復操作，保留所有舊資料與原版。

## 實際證據
200 筆合成保留測試（使用訓練成果原報告，不是此次整合重跑）：Batch02→03 原始 JSON/schema 均100%；exact 33.5%→74.5%；constraints 37.5%→82.5%；no_match exact 0%→84%；false accept 100%→16%（16/100）；false reject 0%→9%。
此次核對 adapter 5 個 SHA256、離線整合及 loopback HTTP 推論替身 8 項測試、靜態結構與 repository locks 通過。未在本環境下載 Qwen / 啟動真實 torch 推論，完整 PostgreSQL、Browser E2E、CI、真實模型組合與效能尚待重新驗收。原 15/15 E2E 是本次修改前的結果，不代表此次真實模型整合已通過。
