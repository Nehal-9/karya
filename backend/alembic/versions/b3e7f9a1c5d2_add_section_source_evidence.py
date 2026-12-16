"""store source evidence for action desk sections

Revision ID: b3e7f9a1c5d2
Revises: a2c6e8f1b4d0
"""
from alembic import op
import sqlalchemy as sa

revision = "b3e7f9a1c5d2"
down_revision = "a2c6e8f1b4d0"
branch_labels = None
depends_on = None

def upgrade() -> None:
    with op.batch_alter_table("case_action_desk_sections") as batch_op:
        batch_op.add_column(sa.Column("source_evidence", sa.Text(), nullable=True))

def downgrade() -> None:
    with op.batch_alter_table("case_action_desk_sections") as batch_op:
        batch_op.drop_column("source_evidence")
