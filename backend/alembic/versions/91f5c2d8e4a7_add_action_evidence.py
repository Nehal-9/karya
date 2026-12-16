"""store provenance for checklist actions

Revision ID: 91f5c2d8e4a7
Revises: 8d4e1f6a2b30
"""
from alembic import op
import sqlalchemy as sa

revision = "91f5c2d8e4a7"
down_revision = "8d4e1f6a2b30"
branch_labels = None
depends_on = None

def upgrade() -> None:
    with op.batch_alter_table("actions") as batch_op:
        batch_op.add_column(sa.Column("evidence_type", sa.String(), nullable=False, server_default="user_entered"))
        batch_op.add_column(sa.Column("source_evidence", sa.Text(), nullable=True))

def downgrade() -> None:
    with op.batch_alter_table("actions") as batch_op:
        batch_op.drop_column("source_evidence")
        batch_op.drop_column("evidence_type")
