# Batch 17｜PostgreSQL 資料庫設計（33 張表）
![增量 ERD](BATCH17_ERD.svg)

原 29 業務表及 migration 0001 不變。本批增加兩個主檔、兩個多對多關聯；不新增個資，不變更庫存。

| 表 | 欄位 | 型別 | 說明 |
|---|---|---|---|
| cuisine_styles | code | VARCHAR(32) PK | 固定菜系代碼 |
| | name | VARCHAR(40) UNIQUE NOT NULL | 中文菜系名稱 |
| | sort_order | SMALLINT UNIQUE NOT NULL | 正整數顯示順序 |
| cooking_methods | code | VARCHAR(32) PK | 固定烹調方式代碼 |
| | name | VARCHAR(40) UNIQUE NOT NULL | 中文烹調名稱 |
| | sort_order | SMALLINT UNIQUE NOT NULL | 正整數顯示順序 |
| recipe_cuisines | recipe_id | BIGINT PK/FK | 食譜 ID，參照 recipes.id；刪除食譜時 CASCADE |
| | cuisine_code | VARCHAR(32) PK/FK | 參照 cuisine_styles.code；RESTRICT |
| recipe_methods | recipe_id | BIGINT PK/FK | 食譜 ID，參照 recipes.id；刪除食譜時 CASCADE |
| | method_code | VARCHAR(32) PK/FK | 參照 cooking_methods.code；RESTRICT |

複合 PK 禁止同一食譜重複標籤；代碼反向索引提供後續統計。關聯只透過已驗證所屬會員的 recipes.id 讀寫；無直接新增/更新分類路由。新增主檔由 migration 0002 一次建立及種植各 12 筆。主檔固定契約，不提供任意修改後台；未來增加代碼應同步 Python/SQL/TS/YAML 與 migration。

推薦請求的分類選擇另存在原 recipe_recommendations.request_json；模型版本及 prompt_version 仍存在舊欄位，食譜內容與分類關聯同一交易提交。歷史舊食譜沒有關聯資料，回傳兩個空陣列。既有資料及主檔由原 migration 管理，不重建 volume。

本機驗收（限隔離開發 DB）：
```sql
SELECT version_num FROM alembic_version;
SELECT count(*) FROM information_schema.tables
 WHERE table_schema='public' AND table_type='BASE TABLE';
SELECT code,name FROM cuisine_styles ORDER BY sort_order;
SELECT code,name FROM cooking_methods ORDER BY sort_order;
SELECT r.id,r.title,c.name AS cuisine,m.name AS method
 FROM recipes r
 LEFT JOIN recipe_cuisines rc ON rc.recipe_id=r.id
 LEFT JOIN cuisine_styles c ON c.code=rc.cuisine_code
 LEFT JOIN recipe_methods rm ON rm.recipe_id=r.id
 LEFT JOIN cooking_methods m ON m.code=rm.method_code
 WHERE r.user_id = 1 -- 將 1 換成自己的測試會員 ID
 ORDER BY r.id;
```
預期 revision 0002，34 張含 alembic_version 的表；主檔各 12 筆。多對多 JOIN 會產生每組組合，僅作查核；API 每組分開讀取。
