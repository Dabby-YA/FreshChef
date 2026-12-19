"""Batch 19：料理完成紀錄新增選填五星評價。"""
from pathlib import Path
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    sql = (Path(__file__).resolve().parents[2] / "database/003_cooking_rating.sql").read_text(encoding="utf-8")
    op.execute(sql.strip().rstrip(";"))


def downgrade():
    raise RuntimeError("評價可能含會員資料，不允許自動刪欄；請使用升級前備份。")
