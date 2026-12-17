# 2026-12-16 Batch 17 密碼長度修訂 — 實際驗收

| 項目 | 結果 |
|---|---|
| 密碼專項及身份 schema 測試 | 56 passed（含新測試及原 schema 回歸） |
| 完整 Python 回歸測試 | 321 passed、10 skipped、184 subtests passed、1 warning |
| 舊 V1.3.5 契約/SQL 及路徑核對 | PASS；33 張業務表、60 API 不變 |
| Repository policy | PASS（ZIP，非 Git clone） |
| TypeScript 前端純邏輯 | PASS |
| TypeScript / Vite production build | PASS，Vite 6.4.6 |
| 實際 PostgreSQL（包括 4 字元登入與改密碼）、GitHub Actions/Pages、線上環境 | NOT RUN；10 項 PG 測試跳過 |

使用原工作區既有已安裝 Python 3.12 依賴與 Node.js 24.24.0 / 既有符合 lock 的 npm 依賴；團隊鎖定的 Node.js 22 未變。此次未重新下載套件、未修改 lockfile。沒有連線正式 DB 或將程式碼上傳 GitHub。歷史 Batch 17 測試結果保留在 docs/batch17_evidence/，本次密碼修訂以此報告為準。
