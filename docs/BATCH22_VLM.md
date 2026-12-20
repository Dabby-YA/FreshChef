# Batch 22 — VLM 影像辨識與辨識結果修正

## 範圍與版本

以 Batch21 為升級基準，保留 61 支 API、33 張業務表、Alembic 0003、LLM Batch03 本機料理推論以及 Batch21 效期提醒日。未新增 migration，未訓練或更換模型，未公開部署。此前端使用 VLM 的 API，不包含 VLM 權重或憑證。

## 使用流程

1. 會員登入 → 我的冰箱 → AI 食材／收據圖片辨識。
2. 選擇食材或收據、相片或行動裝置相機（依瀏覽器支援）、確認傳送告知。只接受單一 JPEG/PNG，5 MiB 內；HEIC 請先轉檔。
3. 查看結果；每個候選名稱可手動更正、選擇模型實際回傳的其他候選、略過或恢復。
4. 信心度為模型提供的自評，並非校準後的正確率；缺少時顯示未提供，不補造數字或候選。
5. 模型只可回傳包裝上可辨識的效期；收據不得推斷效期。使用者須明確勾選採用；修改名稱會取消採用。無標示時可在庫存表單使用 Batch21 的備忘提醒日功能，無規則即維持未知。
6. 每筆點選確認並登記，進入原食材表單，選擇保存方式及其他資料，再儲存。回到辨識列表後已登記候選標為完成，不重複送出。辨識、修改、略過皆不直接建立庫存。若網路中斷而無法確定儲存結果，先查庫存，再決定是否重試。
7. 辨識修正清單暫存於當前前端工作階段；登出、重載後不保留。修正僅透過原庫存 API 儲存，沒有模型再訓練或新修正紀錄資料表。

## 接入真實 VLM（本機後端重新啟動）

在既有私人 .env 或後端啟動環境中設定，不將金鑰上傳 GitHub、貼到聊天或放入前端。（不要重建或覆蓋整份 .env。）

- AI_ENABLED=1
- AI_VISION_MODEL：由 VLM 提供者實際指定的模型識別碼。
- AI_VISION_BASE_URL：可選，獨立相容 OpenAI chat/completions（JSON 及 image_url）的基底 URL。
- AI_VISION_API_KEY：獨立 VLM 金鑰；如指定獨立 base URL，不會沿用料理金鑰；若未指定獨立 URL，沿用既有共用 AI_BASE_URL，並可用獨立金鑰覆蓋共用 AI_API_KEY。
- 現有 AI_RECIPE_PROVIDER 與 Batch03 本機模型配置不改。
- 全容器模式 compose.full.yaml 支援傳入獨立 VLM URL 和金鑰。此批不啟動公開試玩或雲端服務。

未設定可用 VLM、AI 關閉、提供者失敗或輸出不合法時，辨識 API 回報服務不可用，不使用假資料假裝成功。實際供應商必須支援上述請求格式；若隊友採用不同格式，須另做適配器。原圖片經伺服器驗證及重新編碼，再交給模型；程式不將原圖儲存至 OCR 或庫存資料表。外部供應商仍可能依自身政策處理資料；試驗時不要上傳含私人資料的相片或收據，尤其完整姓名、地址、付款資訊。

## 契約與相容性

原 POST /api/v1/ingredients/recognize 保留路徑、food/receipt、items 及既有回應欄位。confidence 現接受 0～1 或 null，alternatives 缺少時預設空陣列；前端及其他客戶端不可假設 confidence 永遠為數值。舊版本契約文件保持可取回，最新契約為 /openapi-batch22.yaml 與 Swagger。後續庫存登記沿用原 API。

## Windows 原地升級

先停止本機前後端，在獨立資料夾解壓本批 ZIP（不要覆蓋專案）。執行來源 scripts/check_release_manifest.py 核對。使用來源 scripts/apply_batch22_update.py --target 既有Batch21路徑，預設唯讀；確認後加 --apply，會備份受影響檔案並核對 SHA256。再次預檢應為 0 files ready for update。遇到受影響檔案有自行修改時停止，不要強制覆蓋。保留 .env、模型、資料庫、原本 Vite 設定及本機資料；沒有 DB migration。

驗收：check_structure.py、check_frontend.py、pytest、前端 npm.cmd run build；隔離 PostgreSQL 測試須確認 127.0.0.1:5434、freshchef_test 及 FRESHCHEF_PG_TEST=1，不能指向主資料庫。再以實際 VLM 測一張單食材和一張多食材、無信心度、錯誤名稱修正、略過、確認登記、庫存來源、收據不猜效期、服務無法使用時的錯誤提示；最後 GitHub CI 與 Release。自動化模型替身只驗證整合流程，不證明真實模型辨識能力。
