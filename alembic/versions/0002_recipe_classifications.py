"""Batch 17：菜系、烹調方式主檔及食譜多對多關聯。"""
from pathlib import Path
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    sql = (Path(__file__).resolve().parents[2] / "database/002_recipe_classifications.sql").read_text(encoding="utf-8")
    for statement in sql.split("-- statement break"):
        op.execute(statement.strip().rstrip(";"))


def downgrade():
    # 禁止直接遺失使用者新版本分類；請走備份/獨立還原流程。
    raise RuntimeError("分類可能含使用者資料，不允許自動刪表；請使用升級前備份。")
