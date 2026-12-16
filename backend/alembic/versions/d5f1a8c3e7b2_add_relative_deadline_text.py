"""store display text for relative deadlines

Revision ID: d5f1a8c3e7b2
Revises: c4e8a2f6b1d0
"""
from alembic import op
import sqlalchemy as sa

revision = "d5f1a8c3e7b2"
down_revision = "c4e8a2f6b1d0"
branch_labels = None
depends_on = None

def upgrade() -> None:
    with op.batch_alter_table("deadlines") as batch_op:
        batch_op.add_column(sa.Column("relative_text", sa.String(length=160), nullable=True))

def downgrade() -> None:
    with op.batch_alter_table("deadlines") as batch_op:
        batch_op.drop_column("relative_text")
