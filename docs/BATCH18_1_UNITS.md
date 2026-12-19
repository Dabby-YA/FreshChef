# Batch 18.1｜賣場比價公制單位正規化

## 調整範圍
- 採買清單勾選比價、手動商品詳細估價：明確公制別名及跨倍率換算。重量統一以克、容量統一以毫升為基準；英文字母大小寫不影響已知公制單位。
- g/G/克/公克：1 克；kg/KG/公斤/千克：1000 克；ml/mL/毫升/cc：1 毫升；L/l/公升/升：1000 毫升。
- 顆、包、盒、份、斤及其他未列單位只能同單位比較。禁止重量與容量互轉、顆數推算重量、包裝或密度推測。食材名稱仍必須完全相同。
- 合併需求前以 BigInt 精確正規化，全部需求合併後才按單一賣場商品包裝容量向上進位。採買清單仍保留原始單位與數量。來源觀測與合成展示價格不混合比較、缺貨及非 TWD 不計入、部分估價不排名。
- 手動估價支援相容需求單位；手動切換單位時請自行確認輸入數量，系統不會悄悄改動需求。
- 本批不修改 API、資料庫、seed、Alembic、LLM、VLM、既有會員資料、依賴鎖定或一週食譜後端預算邏輯。料理星級偏好仍屬後續需求。

## 實際驗收案例

採買牛番茄 520 g、521 g（或 0.521 kg），勾選後應顯示 2 項、1 種需求、牛番茄 1041 克。沿用 repository seed 的合成展示報價（不是即時售價）：

| 賣場 | 每包 | 數量 | 整包估價 |
|---|---:|---:|---:|
| 全聯 | 500 克 / NT$65 | 3 | NT$195.00 |
| 家樂福 | 500 克 / NT$62.4 | 3 | NT$187.20 |
| 愛買 | 500 克 / NT$67.6 | 3 | NT$202.80 |
| 大全聯 | 500 克 / NT$59.8 | 3 | NT$179.40 |
| 好市多 | 1000 克 / NT$117 | 2 | NT$234.00 |

本機若報價資料曾被修改，實際結果依現存報價。未有同名或相容報價仍無法估價。合成展示價格不可當成真實售價。

## Windows 安全原地升級

先停止 Vite（前端終端 Ctrl+C）；保留既有 PostgreSQL、Uvicorn、LLM。於原 Batch18 專案根目錄開啟 PowerShell。將 ZIP 放在 Downloads。

```powershell
$zip = "$HOME\Downloads\FreshChef_AI_V1.3.6_Modern_Batch18.1_LLM_Batch03.zip"
Test-Path $zip
$stage = Join-Path "$HOME\Downloads" ("FreshChef_Batch181_Source_" + (Get-Date -Format yyyyMMdd-HHmmss))
Expand-Archive -LiteralPath $zip -DestinationPath $stage
$source = Join-Path $stage "FreshChef_AI_V1.3.6_Modern"
uv run --no-sync python "$source\scripts\apply_batch181_update.py" --target (Get-Location).Path
```

以上預設只讀。PASS 顯示 10 個待更新來源（已套用則 0），確認後執行：

```powershell
uv run --no-sync python "$source\scripts\apply_batch181_update.py" --target (Get-Location).Path --apply
uv run --no-sync python scripts/check_frontend.py
cd frontend
npm.cmd run build
npm.cmd run dev
```

若預檢 FAIL，請先保留錯誤訊息，不強制覆蓋。腳本以 Batch18 原始雜湊與新來源雜湊驗證變更檔，備份舊檔至 .local-data/batch181-backup-*；保留既有 .env、.local-data 模型、前端 vite.config.ts、資料庫。本批不必重新下載模型、不需 migration、不需重新安裝依賴。若所有服務已關閉，依 Batch17 本機啟動指南重啟現有 PostgreSQL/LLM/API，再啟動前端；不要建立新資料庫。GitHub 請使用獨立 Git clone，待本機驗收後再提交。

## 打包環境的實際驗證

- TypeScript / Vite build：PASS。
- 前端 34 組檢查：PASS，包含公制別名、重量與容量隔離、整包邊界、五賣場展示價格、來源分離。
- 架構靜態檢查：5/5 PASS（保留 60 API、33 業務表）。
- pytest：329 passed、10 skipped（PostgreSQL 實機測試）、184 subtests passed；1 項既有 Starlette 棄用警告。
- Chromium browser E2E fixture：15/15 PASS，包含跨 g/kg 多選、單項商品估價、採買/庫存不異動。
- 未於打包環境執行真實 PostgreSQL、Batch03 模型推論或公開 GitHub Actions；需 Windows 實機驗收後另行推送。
