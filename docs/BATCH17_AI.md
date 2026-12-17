# Batch 17｜LLM 料理推薦規格

沿用原有 OpenAI-compatible Chat Completions text provider；本批沒有新增付費模型或套件。AI 仍為選配，與原有 AI_ENABLED、AI_BASE_URL、AI_TEXT_MODEL、AI_API_KEY、AI_JSON_MODE 等環境變數相容。API key 僅在後端，勿放入 VITE_ 或 GitHub 公開變數。

## 請求與輸出
API-036 POST /api/v1/recipes/recommendations：
```json
{
  "servings": 2,
  "count": 3,
  "difficulty": "all",
  "cuisine_codes": ["japanese", "thai"],
  "method_codes": ["steam", "stir_fry"],
  "exclude_dislikes": true,
  "allow_missing": true,
  "prioritize_expiring": true
}
```
傳空陣列或省略就是不限；null、非陣列、重複或未知代碼 400。兩組同時成立、同組只包含所選代碼的一種或多種。未指定用餐成員/食材/廚具沿用原行為。完整固定代碼及中文名稱請見 backend/recipe_classifications.py 與 V1.3.6 YAML。

提示版本 recipe-v2-batch17。原先食材名稱、快到期、已擁有廚具、飲食限制、人數、筆數等 context 外，提供 cuisine_codes、method_codes、cuisine_catalog、method_catalog。不送家人姓名、帳密、完整會員記錄。模型必須回單一 JSON object，不含 Markdown，例如以下為合成結構樣例（非正式推薦或真實模型結果）：
```json
{
  "recipes": [
    {
      "title": "日式蒸料理",
      "difficulty": "easy",
      "minutes": 15,
      "ingredients": [{"name":"雞蛋","quantity":2,"unit":"顆"}],
      "steps": ["依確認的廚具與食材製作料理"],
      "kitchenware_ids": [2],
      "warnings": [],
      "cuisine_codes": ["japanese"],
      "method_codes": ["steam"]
    }
  ]
}
```
ID 2 為樣例；模型只能用實際 context IDs。模型不能設定庫存 available 或食材 ID，Python 根據 DB 算出。LLM 輸出 schema 仍由 Pydantic 驗證，不宣稱任何供應商保證 schema。模型回傳錯誤代碼/重複/null 屬結構錯誤；指定分類缺少或不符時拒絕該筆，全部不合條件回 200 / data: []；全部結構錯誤回 503。未選分類時接受舊模型格式（空分類），確保相容。模型必須在正常新版輸出填兩組實際分類；其分類語義仍需人工檢視，伺服器無法證明實際料理風格、烹調方式或食用安全。

## 流程
```mermaid
flowchart TD
 A[前端選菜系與烹調方式] --> B[API 驗證選填代碼及會員]
 B --> C[讀有效庫存、廚具與家庭限制]
 C --> D[LLM 生成結構化候選食譜]
 D --> E[重新讀取庫存與限制]
 E --> F{代碼、格式、庫存、廚具及限制符合?}
 F -->|否| G[淘汰候選]
 F -->|是| H[依到期食材優先排序]
 H --> I[同交易保存食譜和分類]
 I --> J[回傳料理卡片及詳情]
```
外部供應商未設定或不可用回原 503，不製造假成功。原過敏比對為保守字串比對而非完整過敏原服務；不可保證安全。模型分類不是偏好記憶，本批不學習使用者歷史。
