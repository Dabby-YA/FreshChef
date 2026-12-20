"""不需 PostgreSQL 的靜態移轉檢查；本工具不代表 SQL 實際執行。"""
import ast, hashlib, json, re, sys
from pathlib import Path
import yaml

ROOT=Path(__file__).resolve().parents[1]
EXPECTED={
    "database/mysql_schema_reference.sql":"18a59e2ec618811a4a65f63286646ddab53b7b5964682b8c88fc391b2200b1b9",
    "database/mysql_seed_reference.sql":"3376a4a37dc03b3520c7c5448855f26ab86792794154707eff948fb53459d727",
    "docs/FreshChef_API_V1.3.5.yaml":"0581096cd8ea843d510e7d530bdadab0418170589b7680e3804b2b34e63a8cb8",
}
def source(path):
    return (ROOT/path).read_text(encoding="utf-8")

def tables(sql):
    return {m.group(1):m.group(2) for m in re.finditer(r"CREATE TABLE (?:IF NOT EXISTS )?(\w+) \(\n(.*?)\n\)",sql,re.S)}

def columns(sql):
    return {line.split()[0].strip('`"') for line in sql.strip().splitlines()
            if line.strip() and not line.strip().startswith(("FOREIGN KEY","PRIMARY KEY","UNIQUE","CHECK","INDEX"))}

def operations(spec):
    return {(p,m):o["operationId"] for p,ms in spec["paths"].items()
            for m,o in ms.items() if isinstance(o,dict) and "operationId" in o}

def main():
    for path,expected in EXPECTED.items():
        assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==expected,path
    print("PASS 原始 YAML/schema/seed SHA256")
    old=tables(source("database/mysql_schema_reference.sql"))
    sql=source("database/001_schema.sql")
    new=tables(sql)
    assert old.keys()==new.keys() and len(new)==29
    for name,body in old.items():
        assert columns(body)==columns(new[name]),name
        pat=r"FOREIGN KEY \((.*?)\) REFERENCES (\w+) \((.*?)\) ON DELETE RESTRICT"
        assert re.findall(pat,body)==re.findall(pat,new[name]),name
        assert re.findall(r"\bUNIQUE \((.*?)\)",body)==re.findall(r"\bUNIQUE \((.*?)\)",new[name]),name
    assert len(re.findall(r"CREATE TRIGGER ",sql))==7
    assert len(re.findall(r"CREATE INDEX ",sql))==6
    assert not any(t in sql for t in ("AUTO_INCREMENT","UNSIGNED","ENGINE=InnoDB","ON UPDATE CURRENT_TIMESTAMP","JSON_LENGTH"))
    assert source("database/seed.sql").count("ON CONFLICT DO NOTHING")==3
    print("PASS 29 表名稱、欄位、外鍵、複合唯一鍵與索引/觸發器數量（靜態）")
    spec=operations(yaml.safe_load(source("docs/FreshChef_API_V1.3.5.yaml")))
    routes={}
    for filename in ("backend/auth.py","backend/avatar.py","backend/ingredients.py","backend/masters.py","backend/family.py","backend/notifications.py","backend/recognition.py","backend/recipes.py","backend/shopping.py","backend/prices.py","backend/nutrition.py","backend/meal_plans.py"):
        node=ast.parse(source(filename))
        for f in ast.walk(node):
            if isinstance(f,(ast.FunctionDef,ast.AsyncFunctionDef)):
                for d in f.decorator_list:
                    if isinstance(d,ast.Call) and isinstance(d.func,ast.Attribute) and isinstance(d.func.value,ast.Name) and d.func.value.id=="router":
                        if not any(k.arg=="operation_id" for k in d.keywords): continue
                        p=ast.literal_eval(d.args[0]).removeprefix("/api/v1")
                        routes[(p,d.func.attr)]=next(ast.literal_eval(k.value) for k in d.keywords if k.arg=="operation_id")
    assert len(spec)==60 and len(routes)==61
    assert all(routes.get(k)==v for k,v in spec.items())
    historical=operations(yaml.safe_load(source("docs/FreshChef_API_V1.3.6.yaml")))
    assert historical==spec
    current=operations(yaml.safe_load(source("docs/FreshChef_API_V1.3.6_Batch19.yaml")))
    assert current==routes
    new_spec=yaml.safe_load(source("docs/FreshChef_API_V1.3.6_Batch20.yaml"))
    assert operations(new_spec)==routes
    batch21_spec=yaml.safe_load(source("docs/FreshChef_API_V1.3.6_Batch21.yaml"))
    assert operations(batch21_spec)==routes
    batch22_spec=yaml.safe_load(source("docs/FreshChef_API_V1.3.6_Batch22.yaml"))
    assert operations(batch22_spec)==routes
    assert batch22_spec["components"]["schemas"]["Recognition"]["properties"]["items"]["items"]["properties"]["confidence"]["nullable"] is True
    estimate=batch21_spec["components"]["schemas"]["ExpiryResult"]
    assert {"source_url","rule_version","reference_date","days"}<=estimate["properties"].keys()
    assert set(estimate["required"])=={"estimated_date","warning"}
    for schema in ("RecipeRequest","MealPlanInput"):
        p=new_spec["components"]["schemas"][schema]
        assert p["properties"]["use_preferences"]["default"] is True and "use_preferences" not in p["required"]
    assert set(routes)-set(spec)=={("/recipes/history/{cooking_id}/rating","put")}
    assert "CHECK (rating BETWEEN 1 AND 5)" in source("database/003_cooking_rating.sql")
    extension=tables(source("database/002_recipe_classifications.sql"))
    assert set(extension)=={"cuisine_styles","cooking_methods","recipe_cuisines","recipe_methods"}
    assert not set(extension)&set(new) and len(new|extension)==33
    print("PASS 60 項原 FastAPI 與新增 API-061 operationId；33 表與星級限制（靜態）")
    assert not list((ROOT/"frontend").glob("src/**/*.js"))
    assert "strict" in json.loads(source("frontend/tsconfig.json"))["compilerOptions"]
    assert "tsc --noEmit" in json.loads(source("frontend/package.json"))["scripts"]["build"]
    for name in ("index.html","admin.html"):
        html=source("frontend/"+name)
        paths=re.findall(r'<script type="module" src="/([^"]+)"',html)
        assert len(paths)==1 and paths[0].endswith(".ts") and (ROOT/"frontend"/paths[0]).exists()
    print("PASS 前端 TypeScript 原始碼與 HTML 模組入口（靜態；非編譯）")
    collection=json.loads(source("postman/FreshChef_Modern_Batch07.postman_collection.json"))
    names={v["name"] for group in collection["item"] for v in group["item"]}
    expected={f'{o["x-api-id"]} {m.upper()} {p}' for p,ops in yaml.safe_load(source("docs/FreshChef_API_V1.3.5.yaml"))["paths"].items()
              for m,o in ops.items() if (p,m) in routes}
    assert len(names)==60 and names==expected
    latest=json.loads(source("postman/FreshChef_Modern_Batch17.postman_collection.json"))
    assert {v["name"] for g in latest["item"] for v in g["item"]}==expected
    batch19=json.loads(source("postman/FreshChef_Modern_Batch19.postman_collection.json"))
    assert {v["name"] for g in batch19["item"] for v in g["item"]}==expected|{"API-061 PUT /recipes/history/{cooking_id}/rating"}
    batch20=json.loads(source("postman/FreshChef_Modern_Batch20.postman_collection.json"))
    assert {v["name"] for g in batch20["item"] for v in g["item"]}==expected|{"API-061 PUT /recipes/history/{cooking_id}/rating"}
    batch21=json.loads(source("postman/FreshChef_Modern_Batch21.postman_collection.json"))
    assert {v["name"] for g in batch21["item"] for v in g["item"]}=={v["name"] for g in batch20["item"] for v in g["item"]}
    batch22=json.loads(source("postman/FreshChef_Modern_Batch22.postman_collection.json"))
    assert {v["name"] for g in batch22["item"] for v in g["item"]}=={v["name"] for g in batch21["item"] for v in g["item"]}
    print("PASS 61 項 Postman 請求與原 60 項對應（靜態）")
    print("5/5 PASS；PostgreSQL、ORM、Vite 實際執行另行驗證。")

if __name__=="__main__":
    main()
