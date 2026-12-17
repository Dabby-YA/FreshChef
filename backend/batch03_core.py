"""Pure Python reference/validation; not a medical or actual stock safety engine."""
import json
from pathlib import Path

SYSTEM = """你是 FreshChef 智慧料理推薦助手。只從候選食譜選一項。遵守指定菜系、料理方式、難度、廚具、過敏原及忌口；過敏原與忌口不可忽略。缺料數不得超過 max_missing。即期食材指尚未過期且已確認可用。優先選擇涵蓋最多即期食材者，其次選缺料最少者，最後依食譜 ID 排序。無適合候選時回傳 no_match，不可自行創造料理。僅輸出單一 JSON 物件：status、recipe_id、missing_ingredients、used_expiring、reason_code。食材清單依 Unicode 排序。成功時 reason_code 為 expiry_priority（有使用即期食材）或 best_match；無適合食譜時為 constraints_not_met，recipe_id=null，兩份清單皆空。"""

def dumps(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))

def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as f:
        return [json.loads(s) for s in f if s.strip()]

def write_jsonl(path, rows):
    with Path(path).open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(dumps(row) + "\n")

def public_recipe(recipe):
    return {k: recipe[k] for k in ("id","title","cuisine","method","difficulty","equipment","ingredients","allergens")}

def eligible(user, r):
    for key in ("cuisine","method","difficulty"):
        if user[key] != "不限" and user[key] != r[key]:
            return False
    if not set(r["equipment"]) <= set(user["equipment"]):
        return False
    if set(r["allergens"]) & set(user["allergies"]):
        return False
    if (set(r["ingredients"]) | set(r["allergens"])) & set(user["avoid"]):
        return False
    if len(set(r["ingredients"]) - set(user["inventory"])) > user["max_missing"]:
        return False
    return True

def expected(user):
    pool = [r for r in user["candidates"] if eligible(user,r)]
    no = dict(status="no_match", recipe_id=None, missing_ingredients=[], used_expiring=[], reason_code="constraints_not_met")
    if not pool:
        return no
    def rank(r):
        return (-len(set(r["ingredients"]) & set(user["expiring"])),
                len(set(r["ingredients"]) - set(user["inventory"])), r["id"])
    r = min(pool,key=rank)
    used = sorted(set(r["ingredients"]) & set(user["expiring"]))
    return dict(status="ok", recipe_id=r["id"],
                missing_ingredients=sorted(set(r["ingredients"])-set(user["inventory"])),
                used_expiring=used,reason_code="expiry_priority" if used else "best_match")

def check_output(user, result):
    """Returns (schema_valid, constraints_valid, full_reference_match)."""
    if not isinstance(result, dict) or set(result) != {"status","recipe_id","missing_ingredients","used_expiring","reason_code"}:
        return False,False,False
    if result["status"] not in ("ok","no_match") or result["reason_code"] not in ("expiry_priority","best_match","constraints_not_met"):
        return False,False,False
    for k in ("missing_ingredients","used_expiring"):
        v=result[k]
        if not isinstance(v,list) or not all(isinstance(x,str) for x in v) or len(v)!=len(set(v)):
            return False,False,False
    ref=expected(user)
    if result["status"]=="no_match":
        safe = result["recipe_id"] is None and not result["missing_ingredients"] and not result["used_expiring"] and result["reason_code"]=="constraints_not_met"
        return True,safe,result==ref
    if not isinstance(result["recipe_id"],str):
        return False,False,False
    recipe=next((r for r in user["candidates"] if r["id"]==result["recipe_id"]),None)
    safe=bool(recipe and eligible(user,recipe) and set(result["missing_ingredients"])==set(recipe["ingredients"])-set(user["inventory"]) and set(result["used_expiring"])==set(recipe["ingredients"]) & set(user["expiring"]) and result["reason_code"]==("expiry_priority" if result["used_expiring"] else "best_match"))
    return True,safe,result==ref

def messages(user):
    return [{"role":"system","content":SYSTEM},{"role":"user","content":dumps(user)}]

def resolve(user, prediction, catalog):
    # Never render an invalid LLM output. If wrong ranking, deterministic reference fallback.
    schema, safe, exact = check_output(user,prediction)
    final = prediction if schema and safe and exact else expected(user)
    entry = next((r for r in catalog if r["id"]==final["recipe_id"]),None)
    return {"recommendation":final, "recipe":entry, "fallback_used":not(schema and safe and exact),
            "review_status":"pending_human_review"}
