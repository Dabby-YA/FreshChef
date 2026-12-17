# Batch 17｜驗收清單

## 基本（根目錄 PowerShell）
```powershell
uv run --locked python scripts/check_release_manifest.py
uv run --locked python scripts/check_repository.py --require-locks
uv run --locked python scripts/check_structure.py
uv run --locked python scripts/check_frontend.py
uv run --locked pytest -q -rs
cd frontend
npm.cmd ci
npm.cmd run build
```
完整 PostgreSQL、真實 E2E、Docker、備份回復仍須 CI 七個 jobs 跑完；見原 .github/workflows/ci.yml 和 BATCH12_E2E、BATCH15_RELEASE_GATES。不要將 FRESHCHEF_PG_TEST=1 指向正式 DB，PG 測試必須是專用 127.0.0.1:5434 / freshchef_test。先檢查 Compose test、環境、migration、seed，或直接讓 GitHub Actions 的隔離 PG service 跑測試（必須檢視 10 項 PG 與 Browser E2E，不可只看綠燈）。

## Swagger UI
1. 8000/docs → POST /auth/register：新測試帳號，201，重複 409。
2. POST /auth/login：200，複製 access_token，Authorize 貼 token（不含 Bearer 前綴，Swagger 加上）。
3. 新增有效食材、啟用自有廚具，若有家庭限制先登記。
4. POST /recipes/recommendations：照 BATCH17_AI 範例，預期 200；若模型關閉預期 503；AI 啟用後才驗證實際輸出。
5. GET /recipes/{id}：同一 id、分類相符；另一帳號 404，未登入 401。
6. 料理完成後 GET /recipes/history：仍帶分類，且原庫存用完/剩餘流程不變。
7. 未傳/兩組 []：原「不限」行為；單組選、兩組選、未知值、重複值、null 各一筆；非法輸入 400；合法但無符合回 []。
8. Postman 可匯入新版 collection。注意依測試環境設定 baseUrl 和登入 token，不使用真實個資。

## 判定
- 既有 29 張表、帳號、食材、食譜保留，新 4 表、revision 0002、分類各 12 筆。
- LLM 回傳代碼與選擇不符不保存；模型自己宣稱 available 或任意廚具不被信任；過敏及舊限制照常生效。
- 選擇日式/泰式＋蒸/炒，推薦標籤只允許選中值，料理內容需人工查核實際菜系及方法。舊食譜顯示尚未分類。
- 不應因推薦而扣除庫存；轉採買/完成/日記原功能可用。
- 未實機執行的項目一律標示待驗（見 batch17_evidence/RESULTS.md）。
