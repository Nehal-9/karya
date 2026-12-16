"""add evidence type to action desk sections

Revision ID: 7c2b8f4a1d9e
Revises: 46aa96daec96
"""
from alembic import op
import sqlalchemy as sa


revision = "7c2b8f4a1d9e"
down_revision = "46aa96daec96"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("case_action_desk_sections") as batch_op:
        batch_op.add_column(sa.Column("evidence_type", sa.String(), nullable=False, server_default="unresolved"))


def downgrade() -> None:
    with op.batch_alter_table("case_action_desk_sections") as batch_op:
        batch_op.drop_column("evidence_type")
