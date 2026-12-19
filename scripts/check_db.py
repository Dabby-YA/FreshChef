"""驗證 PostgreSQL 連線與 33 張業務資料表，排除 Alembic 版本表。"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sqlalchemy import inspect,text
from backend.db import engine
from scripts.check_structure import tables,source
from backend.recipe_classifications import CUISINES,METHODS

def main():
    with engine().connect() as conn:
        actual=set(inspect(conn).get_table_names(schema="public"))
        expected=set(tables(source("database/001_schema.sql")))|set(tables(source("database/002_recipe_classifications.sql")))
        assert actual==expected|{"alembic_version"},f"資料表差異：缺少 {expected-actual}，額外 {actual-expected-{'alembic_version'}}"
        assert conn.scalar(text("SELECT version_num FROM alembic_version"))=="0003"
        rating=next(c for c in inspect(conn).get_columns("cooking_history") if c["name"]=="rating")
        assert rating["nullable"] and str(rating["type"]).upper()=="SMALLINT"
        assert any(c["name"]=="ck_cooking_history_rating" for c in inspect(conn).get_check_constraints("cooking_history"))
        print("PASS 料理紀錄可選 1～5 星欄位及 DB 限制")
        assert dict(conn.execute(text("SELECT code,name FROM cuisine_styles")).tuples().all())==CUISINES,"菜系主檔與契約不符"
        assert dict(conn.execute(text("SELECT code,name FROM cooking_methods")).tuples().all())==METHODS,"烹調方式主檔與契約不符"
        print("PASS 12 種菜系及 12 種烹調方式主檔")
        print(conn.scalar(text("SELECT version()")))
        print("連線成功，33 張業務表及 Alembic 版本表存在")
if __name__=="__main__":
    main()
