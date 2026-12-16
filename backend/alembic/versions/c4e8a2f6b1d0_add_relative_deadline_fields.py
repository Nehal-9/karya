"""support relative source deadlines

Revision ID: c4e8a2f6b1d0
Revises: b3e7f9a1c5d2
"""
from alembic import op
import sqlalchemy as sa

revision = "c4e8a2f6b1d0"
down_revision = "b3e7f9a1c5d2"
branch_labels = None
depends_on = None

def upgrade() -> None:
    with op.batch_alter_table("deadlines") as batch_op:
        batch_op.alter_column("due_on", existing_type=sa.String(), nullable=True)
        batch_op.add_column(sa.Column("deadline_kind", sa.String(), nullable=False, server_default="exact"))
        batch_op.add_column(sa.Column("reference_date", sa.String(), nullable=True))

def downgrade() -> None:
    with op.batch_alter_table("deadlines") as batch_op:
        batch_op.drop_column("reference_date")
        batch_op.drop_column("deadline_kind")
