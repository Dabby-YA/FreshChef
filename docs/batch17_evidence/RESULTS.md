# Batch 17 實際驗收結果

| 項目 | 結果 |
|---|---|
| 來源 SHA256 原契約/SQL references | PASS（3 個原始檔 byte-identical） |
| Python pytest | 272 passed、10 skipped、184 subtests passed；1 warning。使用 Batch 10 已安裝依賴，Python 3.12.16，Linux 適用的依賴版本與本 lock 相符 |
| 結構、repository、60 operationId | PASS（5/5 結構檢查） |
| TS 純邏輯 | PASS，含分類複選與非法代碼 |
| TypeScript tsc + Vite production build | PASS（使用既有匹配 lock 的 Node 依賴；Node 24.24.0，Vite 6.4.6） |
| Alembic 0001 → 0002 離線 SQL 生成 | PASS，未執行 SQL |
| 全新 uv sync / npm ci | 未能完成（網路受限、下載快取缺失）；uv lock --check --offline 成功；未改依賴版本；使用原工作區已安裝依賴驗證 |
| 實際 PostgreSQL migration 與完整 PG 流程 | NOT RUN，環境無 PostgreSQL/Docker，10 項測試跳過 |
| Node 22 / 真瀏覽器 E2E / 容器 / 備份實際還原 | NOT RUN，需 GitHub Actions 或本機驗收 |
| 真實 LLM、雲端部署、正式/Neon DB | NOT RUN，未使用外部服務或金鑰，未操作遠端 |
| 人工視覺/料理風格語義、實際廚具與食用安全 | 待驗；代碼與既有邏輯檢查不等同語義或食安保證 |

原來的 Batch 01～16 證據是歷史資料，不代表本版全部驗收通過。Batch 17 針對推薦單一食譜，暫未開發一週晚餐、偏好記憶與新 VLM。原始來源 manifest 的三個差異保留，詳見 BATCH17_RELEASE.md。
