# FreshChef AI V1.3.6 Modern — Batch 17
日期：2026-12-15。來源：使用者自 GitHub 下載的 FreshChef-batch16.zip，archive commit 2af5e40ecc211627f784e0d326369bf811a315d5。

> 2026-12-16 另含密碼長度修訂：見 [BATCH17_PASSWORD4.md](BATCH17_PASSWORD4.md)。保持 60 API、33 表、Alembic 0002，並保留原始 V1.3.5 契約。

## 1. 開發範圍
- 原 60 項業務 API（API-001～060）編號、路徑、方法及權限不變。
- 智慧推薦 UI-008 新增菜系和烹調方式兩組複選；空選擇表示不限。UI-009 結果、UI-010 詳情、UI-021 料理日記顯示分類。
- 兩組限制同時成立；組內可符合任一或多個已選代碼，不能回傳未選代碼。例如選日式、泰式與蒸、炒，允許日式蒸料理、泰式炒料理；不允許義式炸料理。
- 強化既有 LLM 提示、Pydantic 驗證、後端庫存、過敏、難度、廚具驗證與保存流程；不替換服務商。
- PostgreSQL 業務表 29 → 33，Alembic 0001 → 0002。舊食譜分類為空，不猜測、不更改原欄位。
- 保留 Batch 16 Cloud/Pages 原配置與修正，新增必要 Docker build context 檔案，沒有遠端發布及資料庫操作。
- 本批不含一週晚餐 LLM（Batch 18）、缺料採買擴充（19）、拍照 VLM 擴充（20）、喜好程度（21）、偏好記憶（22）、整合（23）及 Agentic RAG（24）。既有功能原樣保留。

## 2. 重要檔案
| 類別 | 路徑 |
|---|---|
| API | backend/recipes.py、backend/recipe_schemas.py、backend/recipe_rules.py、backend/recipe_classifications.py |
| ORM | backend/models.py |
| DB | database/002_recipe_classifications.sql、alembic/versions/0002_recipe_classifications.py |
| 前端 | frontend/src/recipes.ts，使用原 CSS 和版型 |
| 規格 | docs/FreshChef_API_V1.3.6.yaml（舊 1.3.5 YAML byte-identical） |
| Postman | postman/FreshChef_Modern_Batch17.postman_collection.json |
| DB 及 ERD | BATCH17_DB.md、BATCH17_ERD.svg、BATCH17_ERD.dot |
| AI 提示及輸出 | BATCH17_AI.md |
| 測試 | tests/test_recipe_classifications.py、tests/test_pg_recipes.py、scripts/check_frontend.py、e2e/ |
| 部署 | deploy/api.Dockerfile、deploy/cloud.Dockerfile、deploy/nginx.conf、.dockerignore |
| 操作及回復 | BATCH17_INSTALL.md、BATCH17_ACCEPTANCE.md |
| 證據 | batch17_evidence/RESULTS.md |

## 3. 來源完整性與交付規則
使用最新上傳的 GitHub ZIP，並非重新使用上一版助理 ZIP。原 release manifest 有 251 個條目，缺失 0；其中 .gitignore、frontend/src/api.ts、scripts/import_nutrition.py 三個檔案 SHA256 不符（內容確有變更，保留 GitHub 提供內容）；三個歷史契約/SQL reference 的原始 SHA256 完全相同。不能由雜湊推斷變更是誰提交的。新清單針對本次交付重新生成；不代表原來源已簽章或通過安全掃描。設定 LF 避免 GitHub checkout CRLF 改變文字檔雜湊，原 YAML 與 MySQL reference 保留 -text -eol。測試快取、.env、資料庫備份、node_modules、.venv、dist 不在 ZIP。

歷史 Batch 文件、原始 12 份交接文件保留以供追溯；數據、版本、驗收狀態以本批文件為準。雲端正式環境請先備份、在隔離 DB 驗證並由負責人確認後再部署。
