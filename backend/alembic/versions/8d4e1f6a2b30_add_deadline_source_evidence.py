"""store source evidence for extracted deadlines

Revision ID: 8d4e1f6a2b30
Revises: 7c2b8f4a1d9e
"""
from alembic import op
import sqlalchemy as sa


revision = "8d4e1f6a2b30"
down_revision = "7c2b8f4a1d9e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("deadlines") as batch_op:
        batch_op.add_column(sa.Column("source_evidence", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("deadlines") as batch_op:
        batch_op.drop_column("source_evidence")
