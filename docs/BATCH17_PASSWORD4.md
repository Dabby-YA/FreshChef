# FreshChef AI V1.3.6 Modern — Batch 17 密碼長度修訂
日期：2026-12-16。此版以 2026-12-15 交付的 Batch 17 ZIP 為基礎，保留已開發的智慧料理推薦及所有既有功能。

## 需求及範圍

會員與管理員密碼統一 **最少 4 字元、最多 128 字元**。不限定數字，也不限定必須剛好 4 字元；原本的長密碼仍可使用。空值、3 字元以下、129 字元以上及非字串均不接受。前台涵蓋註冊、登入、修改及重設密碼；管理後台涵蓋登入及管理員建立腳本。既有管理後台沒有自助重設或修改管理員密碼的功能，本次不增加新 API。

此版僅依要求放寬長度，**4 字元只建議用於隔離的課堂展示/開發測試，不宜作為真實公開帳號的安全政策**。公開環境或正式上線，建議採用至少 15 字元的單因素帳號密碼政策（參考 NIST SP 800-63B-4 FAQ：https://pages.nist.gov/800-63-4-Implementation-Resources/faqs/index.html）。不把測試密碼放入正式帳號、程式碼、.env 或 GitHub repository。保留既有密碼雜湊、JWT、權限、登出與登入限流，不會重設任何既有密碼。先前已存在不足 4 字元的管理員密碼（若有自行繞過原建帳腳本建立）須更換為合規密碼才能登入。

## 變更檔案
| 路徑 | 內容 |
|---|---|
| backend/schemas.py | 會員與管理員共用 4～128 字元驗證規則 |
| backend/main.py | Swagger 新版說明 |
| frontend/src/member.ts | 登入、註冊、修改及重設密碼表單 minlength=4 |
| frontend/src/admin.ts | 後台登入表單 minlength=4 |
| scripts/create_admin.py | 讀取共用密碼規則、提示及建立驗證；不覆寫既有帳號 |
| docs/FreshChef_API_V1.3.6.yaml | 六個密碼欄位的長度限制同步；原 V1.3.5 YAML 保留 |
| postman/FreshChef_Modern_Batch17.postman_collection.json | 新版密碼政策說明（不含已設定的真實密碼） |
| tests/test_schemas.py | 修正歷史 8 字元測試預期 |
| tests/test_password_policy_batch17.py | 新增密碼邊界、Swagger、HTTP 驗證、建帳雜湊與前端測試 |
| tests/test_pg_workflow.py | CI 隔離 PostgreSQL 帳號流程使用隨機 4 字元測試密碼 |
| README.md、docs/BATCH17_INSTALL.md、docs/BATCH17_RELEASE.md | 指向最新規則 |
| docs/BATCH17_PASSWORD4.md、docs/password4_evidence/ | 本次修訂及驗收紀錄 |
| RELEASE_MANIFEST.sha256 | 重新計算完整來源 SHA256 |

歷史文件、原 V1.3.5 YAML、舊交接檔及既有驗收紀錄照原樣保存（可能仍提及舊規則）。本次不改 PostgreSQL schema／seed／migration、60 API 編號、不加入新套件、不更改任何部署地址或 GitHub 設定。Batch 17 資料庫仍是 Alembic 0002、33 張業務資料表。

## GitHub 更新方式
1. 在現有團隊 Git repository 建立新分支，例如 `git switch -c fix/batch17-password-min4`。確認 Git working tree，備份其他組員變更。
2. 從解壓的完整 Batch 17 修訂版，按上述清單合併變更；不要直接覆蓋組員已修改的其他檔案。已沿用本版原始 ZIP 可直接用完整內容，但保留 repo 原 .git、.env、local DB 和其他本機設定。**如果目前 GitHub 有不同的程式碼/設定，須合併差異而非直接覆蓋；全包 manifest 只適用於本次完整 ZIP 的檔案集合。**
3. 檢查 Git diff，確認沒有真實憑證、.env、node_modules、.venv、dist 或 DB 備份。執行 GitHub Actions，PR review 後合併；後端依既有雲端流程部署，再重新發布 GitHub Pages。僅更新 Pages 不會同步後端密碼驗證。
4. 已完成 Batch 17 Alembic 0002 者不需要重新 migration 或 seed。若仍在 Batch 16，必須先依原 BATCH17_INSTALL.md 備份及 upgrade 0002。
5. 新增測試管理員可在正確的隔離資料庫執行 `uv run --locked python scripts/create_admin.py`，依提示輸入名稱與符合長度的密碼。既有帳號可繼續使用原密碼；腳本不會替換同名帳號。雲端管理員須透過授權的後端環境建立。

## 驗收
- `uv run --locked pytest -q tests/test_password_policy_batch17.py tests/test_schemas.py`
- `uv run --locked python scripts/check_structure.py`
- `uv run --locked python scripts/check_release_manifest.py`（完整原始 ZIP）
- `cd frontend; npm.cmd ci; npm.cmd run build`
- 在隔離測試環境：前台 3 字元註冊不通過、4 字元註冊與登入通過；重設密碼／修改密碼至 4 字元後，舊 session 仍須撤銷；管理員用 CLI 建立並登入；較長既有密碼仍可登入。
- 檢視 docs/password4_evidence/RESULTS.md；離線通過不代表外部網站及 PostgreSQL 已部署／驗收。
