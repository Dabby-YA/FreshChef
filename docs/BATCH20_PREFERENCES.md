# Batch 20｜料理偏好記憶與 AI 個人化推薦

## 範圍

- 智慧料理推薦（UI-008）：預設勾選「依我的料理偏好推薦」，可逐次關閉。
- 一週晚餐（UI-016）：預設勾選「依我的料理偏好排餐」，可逐次關閉。
- 料理日記（UI-021）保留 Batch19 新增、修改、取消單次料理星級的能力。下一次推薦或新計畫重新讀取評價；舊推薦與已保存七餐計畫不回溯改寫。
- 原 Batch17 × FreshChef LLM Batch03、Batch18 採買多選／賣場卡片、Batch18.1 公制換算、Batch19 五星評價均保留。
- 維持 V1.3.6、61 項 API、33 張業務表、Alembic 0003 (head)；**無新 migration、無模型重訓、無新套件與新服務**。
- API-036 POST /recipes/recommendations、API-059 POST /meal-plans 新增選填布林 `use_preferences`；預設 true，false 使用舊有順序。拒絕字串、數字、null 等非布林值。舊客戶端可不傳。
- 最新 API 文件：`/openapi-batch20.yaml`、`/openapi.json`、Swagger `/docs`。Batch19 及更早 YAML 不變。

## 偏好計算方式

以目前會員本人最近最多 100 筆有星級的料理完成紀錄（依完成時間及 ID 由新至舊）作為依據。未評價不計入；修改星級取最新值，取消排除。3 星中性、4/5 星正向、1/2 星負向。這是每次請求從既有資料重算的伺服器端偏好（不是另存永久推薦規則），每個類別去除重複標籤；料理食材來自已保存食譜，不代表全數實際食用。相同料理的每次完成可獨立貢獻信號。

每一標籤使用「星級減 3 的總和 ÷（評價次數 + 2）」，兩筆虛擬中性評價降低小樣本影響。以確切有理數計算，分別取標籤平均後加權：

| 特徵 | 權重 |
|---|---:|
| 同名料理 | 4 |
| 食材 | 2 |
| 菜系 | 2 |
| 烹調方式 | 1 |

食材採窄範圍同義名稱：牛番茄／西紅柿 → 番茄、板豆腐 → 豆腐；一般水、油、鹽等不列為偏好標籤。不可將偏好別名當作過敏判斷，也不把所有大豆製品或肉類切部視為相同偏好。無評價或全部中性時完全保留舊排序。舊紀錄沒有菜系、烹調方式時不猜分類。所有評價值、日記及會員身分均不傳給模型；候選清單及順序可能間接反映偏好。沒有 LLM fine-tuning、自動永久排除或承諾每次一定推薦高星料理。

### 智慧推薦

Batch03 只從已通過食材、廚具、菜系、烹調方式、難度與限制的原有 10 道示範候選中選擇。仍維持原有即期數（如啟用）、缺料數優先。相同最佳庫存優先層內如偏好分數有差異，先把最高分候選層（最多四道）交給既有 Batch03 模型選擇；其他料理可於後續輪次進入候選。沒有分數差異時沿用原本最多四道候選。模型可能回 no_match；從 Hotfix2 起，合法的多候選 no_match 可進行一次受限真實重試，最後仍不偽造結果、不自動替代、不放寬過敏限制。回傳候選經原始安全驗證後，先即期、再按會員分數排序；無信號維持原順序。外部 provider 模式不將偏好資料放進 prompt，僅在其回傳的合格候選上重排，候選不足或回空時不能保證有偏好料理。

### Batch 20 修補 1｜LLM 選擇與庫存事實分離

2026-12-19 Windows 診斷顯示：直接單候選推論 HTTP 200、完整驗證通過（7.5 秒）；實際台式炒料理有 R01／R02／R19 三個候選，偏好開／關皆回 R01，卻因模型輸出的缺料或即期資料與庫存事實不一致而使限制檢查為 False，原版返回 503。這不是服務未設定的證據。

修補後仍要求模型提供合法結構與成功選擇的 ID，不能自創或選候選外食譜。若成功選擇的庫存中繼資料不一致，後端使用候選清單及當時有效庫存重新計算缺料、使用即期食材及原因，再通過原始限制驗證才接受。Hotfix1 當時的合法 no_match 保持空清單（Hotfix2 加入下述受限重試）；不合法結構、矛盾拒絕狀態、未知 ID、實質限制不符及推論服務錯誤仍拒絕。不改 LLM prompt、權重、偏好公式、外部 provider 或原始模型評估器。推薦仍經最新資料複核，不扣庫存。修補不等同保證模型排名正確或食用安全。

**Windows 原地修補已升級 Batch20 的專案：** 先停止 FastAPI 後端（Ctrl+C），保留模型、Docker、Vite。將修補 ZIP 另行解壓至 Downloads 暫存目錄（資料夾名稱可自訂），依下列指令驗證來源及預檢；不得覆蓋整個專案。

```powershell
cd "$HOME\Documents\期末文件\FreshChef_AI_V1.3.6_Modern"
$zip = "$HOME\Downloads\FreshChef_AI_V1.3.6_Modern_Batch20_Hotfix1_LLM_Batch03.zip"
$stage = Join-Path "$HOME\Downloads" ("FreshChef_Batch20_Hotfix1_" + (Get-Date -Format yyyyMMdd-HHmmss))
Expand-Archive -LiteralPath $zip -DestinationPath $stage
$source = Join-Path $stage "FreshChef_AI_V1.3.6_Modern"
uv run --no-sync python "$source\scripts\check_release_manifest.py" --zip $zip
uv run --no-sync python "$source\scripts\apply_batch20_hotfix.py" --target (Get-Location).Path
```

預檢 PASS 後執行：

```powershell
uv run --no-sync python "$source\scripts\apply_batch20_hotfix.py" --target (Get-Location).Path --apply
uv run --no-sync python -m pytest tests/test_batch03_ranking.py tests/test_preferences.py -q
```

備份至 .local-data/batch20-hotfix1-backup-*，只列入來源程式、文件、測試、manifest 及修補工具，不碰 .env、DB、adapter 或 Vite。重新啟動 FastAPI 再測試網頁 A/B；UI 版本仍顯示 Batch20。若重新執行原診斷，原始模型 VALIDATION 可能還是 (True, False, False)，重算驗證後 RESULT 應可 PASS。實際使用者環境尚須驗收。修補版開發測試：19 項針對性測試、完整離線 pytest 362 passed / 10 skipped (PostgreSQL) / 184 subtests passed。真實模型及 Windows 瀏覽器仍需複驗。

### Batch 20 修補 2｜精簡輸入與有限真實重試

2026-12-19 使用 Windows 真實 Batch03 推論驗證：合成測試帳號有 27 種食材、4 種廚具、10 筆合成已評價料理，關閉偏好時合格候選 10 道、送入 R01/R02/R05/R06；開啟時送入最高偏好 R05。兩者回合法 no_match，但參考結果分別為 R01、R05。精簡至 12 種候選相關食材的四候選情境仍回 no_match；R05 單候選搭配 3 種食材及 R01 單候選搭配 4 種食材均實際回 ok、正確 ID，原始驗證三項皆 True。

- 每輪只傳目前候選所需且實際有效的庫存食材及即期食材，廚具、缺料數、菜系、方式、難度及限制仍依原規則。
- 多候選推論返回結構合法且一致的 no_match 時，以該輪最高優先、原本合格的第一道候選，精簡輸入後重新呼叫真實模型一次。整個推薦請求最多額外一次呼叫；不對單候選拒絕、輸出錯誤或傳輸失敗重試。
- 重試仍要求真實模型成功選擇、Hotfix1 中繼資料驗證與最新庫存／限制複核。最終 no_match 回空或保留前輪已驗證結果。無規則冒充模型成功，也無固定推薦 R01 或 R05。
- 可能增加一次推論耗時；不保證每次推薦成功或參考排序完全一致。未變更 Batch03 權重、SYSTEM、偏好分數、原始評估器、外部 provider、資料表或 API。

**只支援已套用 Hotfix1 的本機累積更新：** 停止 FastAPI（Ctrl+C），保留 Docker、模型與 Vite，另行解壓 ZIP，完成 SHA256 與來源預檢後才套用。備份至 .local-data/batch20-hotfix2-backup-*；不碰 .env、資料庫、模型、前端或鎖檔。

```powershell
cd "$HOME\Documents\期末文件\FreshChef_AI_V1.3.6_Modern"
$zip = "$HOME\Downloads\FreshChef_AI_V1.3.6_Modern_Batch20_Hotfix2_LLM_Batch03.zip"
$stage = Join-Path "$HOME\Downloads" ("FreshChef_Batch20_Hotfix2_" + (Get-Date -Format yyyyMMdd-HHmmss))
Expand-Archive -LiteralPath $zip -DestinationPath $stage
$source = Join-Path $stage "FreshChef_AI_V1.3.6_Modern"
uv run --no-sync python "$source\scripts\check_release_manifest.py" --zip $zip
uv run --no-sync python "$source\scripts\apply_batch20_hotfix2.py" --target (Get-Location).Path
```

預檢 PASS 且來源一致後：

```powershell
uv run --no-sync python "$source\scripts\apply_batch20_hotfix2.py" --target (Get-Location).Path --apply
uv run --no-sync python -m pytest tests/test_batch03_ranking.py tests/test_preferences.py -q
uv run --no-sync alembic current
uv run --no-sync uvicorn backend.main:app --host 127.0.0.1 --port 8002
```

測試帳號不必再次匯入。固定相同的 27 食材、4 廚具、1 人份、1 道、不限菜系／方式／難度、不允許缺料、關閉即期優先，分別關閉與開啟偏好；期待關閉 R01 或其他模型合法選擇、開啟 R05，並查 request_json、model、status 和候選結果，確認是真實推論保存結果。Hotfix2 測試替身重現多候選誤拒與單候選成功，另驗證最終 no_match、單候選拒絕、重試上限、缺料／即期及異常回應；不能當作新版已通過真實模型測試。

### Batch 20 修補 3｜偏好隔離測試條件修正（僅測試與文件）

Windows 實機已驗證 Hotfix2：同一合成會員的推薦紀錄 21（偏好 false）為番茄炒蛋、22（偏好 true）為鹽烤鮭魚，兩筆均為 freshchef-llm-batch03 / success，除偏好開關的請求 JSON 相同。七日晚餐計畫 4、5 各有七種菜色、兩人、預算 1500、整包展示估價 1220.64，首日分別為番茄雞蛋豆腐飯、高麗菜蛋豆腐飯，使用者確認取回均成功。本機非 PG pytest 為 364 passed、11 skipped（10 項隔離 PG、1 項 Windows symlink 權限限制）、184 subtests passed，結構、前端檢查與 build 通過。

隔離 PostgreSQL 首次測試在 tests/test_pg_recipes.py 的第二位會員斷言失敗：該會員有兩天內到期的雞蛋，且當時請求使用預設即期優先 true。正確的排序因此先選番茄炒蛋，而非無即期食材的清炒高麗菜。修補僅更正這項測試的條件：先驗證 true 時仍回番茄炒蛋，再以 prioritize_expiring=false、同一會員與同一庫存條件分別開啟與關閉偏好，兩者都應回清炒高麗菜；再檢查該會員無料理日記。原會員評價修改、取消、七餐快照、DB 限制、跨會員隱私等測試仍保留。

本修補沒有變更任何 backend、frontend、schema、設定或模型檔案。使用 Hotfix2 相同執行期程式，在開發環境以實際 validate_candidate 與 rank_recipes 函式重現上述四種組合，全部符合預期；完整隔離 PG 尚待 Windows 複驗。精確選擇 PG 檔案用 PowerShell 的 Get-ChildItem 列出 tests/test_pg_*.py，避免 -k test_pg_ 額外選到發布工具的單元測試。

**已套用 Hotfix2 的 Windows 測試環境：** 解壓此修補 ZIP 到新目錄、確認 SHA256，預檢 apply_batch20_hotfix3.py 後加入 --apply。僅五個發行檔更新（README、manifest、本文件、更新器及 PG 測試檔案），會自動備份至 .local-data/batch20-hotfix3-backup-*。不用停止運行中的服務，也不用重跑 Migration。使用既有隔離 5434/freshchef_test 連線，切勿用 5435 開發資料庫跑整合測試。

```powershell
$pgTests = @(Get-ChildItem tests -Filter "test_pg_*.py" -File | ForEach-Object { $_.FullName })
uv run --no-sync python -m pytest -q -rs @pgTests
```

期望 10 項 PostgreSQL 整合測試皆 PASS；修補完成不等同全部測試通過。

### 一週晚餐

仍使用原本七道固定候選、完整整包報價及原份量。在合乎預算、工具、家庭限制及完整報價的組合中，依序最大化不同菜色數、最大化七餐偏好總分、最小化整包總成本；安排日序時每輪不同菜色先依偏好，再依原候選順序。偏好可能使同等多樣性的可行計畫較貴，但**絕不超過指定預算**。若七道皆可排入，菜色組成不會為偏好犧牲多樣性，但較喜歡的料理可以排前面。原型七道皆暫定台式家常（不捏造外國菜系）；主烹調方式明確標為炒或蒸，因此目前菜系分數無法區分七道，須擴充候選後才能在週計畫中體現不同菜系占比。仍是預算式晚餐規劃，不是全日營養或減重計畫。

## Windows 對 Batch19 累積原地升級

沿用原專案 `C:\Users\student\Documents\期末文件\FreshChef_AI_V1.3.6_Modern`，不要開 GitHub clone 來操作本地資料庫。先停止 Vite 與 FastAPI 終端（Ctrl+C），Docker PostgreSQL 與模型可保留運行。**不重建資料庫、不重跑 seed、不需要 Alembic upgrade**。確認專案與資料庫目標；不符合即停止。

```powershell
cd "$HOME\Documents\期末文件\FreshChef_AI_V1.3.6_Modern"
Get-Content README.md -Encoding UTF8 -TotalCount 3
uv run --no-sync python -c "from backend.db import database_url; u=database_url(); assert (u.host,u.port,u.database,u.username)==('127.0.0.1',5435,'freshchef_batch17','freshchef_app'); print('PASS: local DB target')"
uv run --no-sync alembic current
```

應為 Batch19 與 0003 (head)。雖然無 schema 變更，仍建議依 Batch19 指南先執行 pg_dump、pg_restore -l、docker cp、Get-FileHash；備份只留本機。
先下載 Batch20 ZIP，存在 Downloads，再執行：

```powershell
$zip = "$HOME\Downloads\FreshChef_AI_V1.3.6_Modern_Batch20_LLM_Batch03.zip"
Test-Path $zip
$stage = Join-Path "$HOME\Downloads" ("FreshChef_Batch20_Source_" + (Get-Date -Format yyyyMMdd-HHmmss))
Expand-Archive -LiteralPath $zip -DestinationPath $stage
$source = Join-Path $stage "FreshChef_AI_V1.3.6_Modern"
uv run --no-sync python "$source\scripts\check_release_manifest.py" --zip $zip
uv run --no-sync python "$source\scripts\apply_batch20_update.py" --target (Get-Location).Path
```

先核對預檢 PASS，再更新。待更新來源中若有本機自行改動，拒絕覆蓋；先確認差異、不任意刪除。本機配置、資料庫、模型、Vite proxy 及環境資料不列在更新清單。

```powershell
uv run --no-sync python "$source\scripts\apply_batch20_update.py" --target (Get-Location).Path --apply
uv run --no-sync python scripts/check_frontend.py
uv run --no-sync python scripts/check_structure.py
uv run --no-sync alembic current
uv run --no-sync python scripts/check_db.py
cd frontend
npm.cmd run build
cd ..
```

更新器備份至 .local-data/batch20-backup-*。原專案如有自訂 Vite 設定，整個本機 manifest 可能因原本自訂檔案不一致；以原 ZIP、乾淨解壓來源及 Git clone 的 manifest 核對發行內容，不為通過驗證而覆寫自訂配置。不要把 .env、資料庫 dump、模型或備份上傳 GitHub。

## 本機人工驗收（未在開發沙箱實跑）

1. 確認原 LLM 與 FastAPI 健康端點：`http://127.0.0.1:8010/health`、`http://127.0.0.1:8002/api/v1/health`。如已停止，使用 Batch19 原啟動方式；FastAPI `uv run --no-sync uvicorn backend.main:app --host 127.0.0.1 --port 8002`，frontend `npm.cmd run dev`（保留本機 5174）。Ctrl+F5，前後台顯示 Batch20。
2. 用測試帳號於料理日記設定已完成料理 5 星與 1 星，再在智慧推薦勾選偏好。若要比較同等候選，測試用品名可包含番茄、雞蛋、高麗菜、蒜頭、杏鮑菇、胡椒、食用油、鹽，有效期限未到且設定相同，擁有炒鍋，菜系台式、烹調炒；其他輸入（人份、難度、缺料、即期等）保持一致。比較偏好開關的結果，或在 Model 無匹配時重查限制，不把模型 no_match 判為虛假成功。測試不得登記假的過敏資訊到真實家庭帳號。
3. 修改喜愛料理為 1 星或取消評價，重新推薦；資料庫不需重啟、不扣庫存；沒有評價的另一測試帳號仍為原排序。真實小模型可能選擇不同候選，不以跨條件比較判斷排序是否正確。
4. 設定炒鍋、電鍋與七餐預算（如 1500 元、2 人）建立新計畫；切換開關另存一份，確認 7 天、完整需求量、預算內、多樣性優先，舊計畫編號仍可取回相同快照。報價為展示估價。
5. 回歸 Batch18/18.1：牛番茄 520g+521g = 1041 克；確認原賣場卡片及整包估價。確認登入、庫存、星級編輯/取消、後台。
6. 本機驗收後，在 Git clone 從已驗收 Batch19 commit c708519 建立 `feature/batch20-preferences`，只同步新版 manifest 所列來源；GitHub CI 七組工作均完成再封存 Batch20。尚未推送、未合併或正式部署。

## 開發驗證結果

- 離線 pytest：359 passed、184 subtests passed。10 項 PostgreSQL 整合測試因執行環境缺少 PostgreSQL 未執行；其中既有 PG recipe 測試已擴充偏好開關、改星、會員隔離、取消評價的真實 API 流程。
- 實際 SQL 查詢的 SQLite 隔離 fixture：測試最近 100 筆、跨會員隔離、無評價／取消與修改；不等同 PostgreSQL 全流程。
- TypeScript/Vite 正式 build、前端資料處理檢查、結構檢查通過。
- Chromium executable 在目前沙箱不存在（啟動被拒絕），Browser Fixture E2E 未完成；已擴充瀏覽器測試兩個開關及 HTTP body 斷言。CI／本機仍須驗收。
- Batch03 模型只以測試替身測試候選協議與安全優先，未在此處執行真實權重。
