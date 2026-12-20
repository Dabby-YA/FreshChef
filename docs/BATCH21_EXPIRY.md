# Batch 21｜食材保存提醒日推算與來源管理

## 範圍及相容性
基準：Batch20 Hotfix3（GitHub v1.3.6-batch20，707cd04）。不承接 Batch20.1 試玩環境與 Batch20.2 雲端部署。保留 FastAPI、PostgreSQL、TypeScript、Vite、61 支契約 API、33 張業務表、Alembic 0003、FreshChef LLM Batch03。模型權重、訓練資料及私人設定不隨包提供。

原 API-020 POST /api/v1/ingredients/estimate-expiry 由固定空值改為可核對的規則查詢，需有效會員憑證，僅預覽、不建立或修改食材。原欄位 estimated_date（可為 null）、basis、warning 不變；成功時額外選填 source_url、rule_version、reference_date、days。舊 YAML 保留，新 YAML 為 /openapi-batch21.yaml，Swagger 顯示新規格。

## W1 規則與限制
**以下天數為本專案保守的家庭備忘提醒設定，不是有效期限、保存承諾或食用安全判斷。** 起算日算第 1 天。例如 12/20 購買高麗菜，提醒日為 12/26；當日提醒的食材即 12/20。勿將已過日期截斷為今天。若產品有更早標示、保存史不明、經切洗加工或溫度不符，不可依此推算判斷食用安全。冷藏條件須持續符合 4°C 以下和產品標示、衛生保存條件。所有來源為參考資料，不代表針對個別產品驗證。

| 完全相符名稱 | 保存 | 備忘天數 | 起算 | 來源及適用條件 |
|---|---|---:|---|---|
| 高麗菜 | 冷藏 | 7 | 購買日 | NC State Extension；完整未切生菜 |
| 菠菜 | 冷藏 | 2 | 購買日 | UConn Extension；未切生菜 |
| 小白菜 | 冷藏 | 2 | 購買日 | Purdue Extension；未切生菜 |
| 紅蘿蔔 | 冷藏 | 14 | 購買日 | NC State Extension；完整未切 |
| 牛番茄 | 常溫 | 2 | 購買日 | NC State Extension；完整成熟、涼爽通風，不適用高溫 |
| 雞蛋 | 冷藏 | 14 | 購買日 | FoodSafety.gov；完整帶殼生蛋、冷鏈可信 |
| 雞胸肉 | 冷藏 | 1 | 購買日 | FoodSafety.gov；新鮮生禽肉，購買當日即提醒 |
| 豬肉片 | 冷藏 | 1 | 購買日 | TFDA 一般豬肉保存條件；薄片無直接驗證，採當日提醒，不套用一般豬肉較長期限 |
| 板豆腐 | 冷藏 | 3 | 開封日 | OSU Extension；已開封水裝生豆腐、潔淨容器與清水冷藏；未開封依產品標示，散裝或保存史不明不適用 |

來源：
- [NC State Extension](https://foodsafety.ces.ncsu.edu/wp-content/uploads/2020/04/Storing-and-Freezing-Produce_April2020.pdf)
- [UConn Extension](https://foodsafety.uconn.edu/storing-fresh-garden-produce/)
- [Purdue Extension](https://extension.purdue.edu/foodlink/food.php?food=bok+choy)
- [FoodSafety.gov](https://www.foodsafety.gov/food-safety-charts/cold-food-storage-charts)
- [TFDA](https://www.fda.gov.tw/tc/includes/GetFile.ashx?id=f639083075615333779&type=1#page=59)
- [Oregon State University Extension](https://extension.oregonstate.edu/ask-extension/featured/does-tofu-expire)

非九種名稱、保存方式不符、日期順序錯誤、未開封豆腐或超出日期範圍會回 null，不模糊比對、不擅自補日期。勾選或確認仍不能取代實際食材安全判斷。W1 規則版本為 w1-reminder-2026-12-20-v1。

## 前端
1. 新增／修改食材：輸入名稱、保存方式、購買日，適用時輸入開封日；按查詢效期估算。
2. 檢視預覽、理由與條件、原始來源；未取得估算可維持未知。
3. 只有空白日期或既有估算日期可採用；有標示或人工登記日期時不覆蓋。確認後只填入表單，另按儲存食材才寫入 DB。
4. 表單內變更名稱／保存方式／購買／開封日會清除原估算；不改既有標示日期。API 的 PATCH 仍維持原有差異更新契約，外部客戶端負責重新核對條件。
5. 庫存顯示來源、支援來源篩選（在 API 已回傳清單內篩選），首頁標示估算，推薦選擇食材亦區分來源。原通知、庫存狀態等仍依登記日期運作；不是攝食安全評估。
6. 資料庫仍使用原 expiry_date / expiry_source（label、estimated、unknown）。來源網址、規則版本只回傳預覽，不新增持久化來源表；既有或人工選填 estimated 的資料不假設必來自 W1。

## Windows 累積升級
1. 解壓 Batch21 ZIP 到獨立資料夾，不要直接覆蓋原工作目錄。
2. 使用包內 scripts/check_release_manifest.py 確認 SHA256。以包內 scripts/apply_batch21_update.py --target 原 Batch20 Hotfix3 專案唯讀預檢；預檢成功後才考慮 --apply。異動檔案必須為已知基準或已是新版；失配時停止，不可跳過。
3. 更新會備份變動的舊檔到 .local-data/batch21-backup-*，逐檔核對；失敗回滾已更新檔案。未列入更新的本機配置、.env、.venv、模型、資料庫不觸碰。無 Alembic migration。
4. 重新執行原有依賴和後端／前端驗收，確認服務指向獨立測試 DB 再進行 PostgreSQL 測試。進行前注意目前 terminal 所在目錄（不要混用 GitHub repo 和試玩專案）。
5. 手動驗收：高麗菜有結果且來源可點；已有產品日期不可覆蓋；改冷凍不回傳估算；豆腐缺開封日維持未知；採用後未儲存不可寫入 DB；儲存後顯示 estimated、來源篩選有效；檢查其他會員隔離、通知及推薦仍運作。
6. 本階段不發布 GitHub Release，不開放公網，不改 LLM，待 Windows／隔離 PostgreSQL／CI 及實機確認後再封存。

## 測試
新增九種規則與不支援條件、日期邊界、API 會員驗證、無寫入、OpenAPI 相容性測試；前端離線來源篩選與防覆蓋測試，隔離 PostgreSQL 工作流新增估算預覽／儲存／隔離／提醒案例。實際執行結果隨交付說明提供；不可將未執行的測試視為 PASS。
