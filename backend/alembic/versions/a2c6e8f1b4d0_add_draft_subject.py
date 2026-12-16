"""add editable subject to correspondence drafts

Revision ID: a2c6e8f1b4d0
Revises: 91f5c2d8e4a7
"""
from alembic import op
import sqlalchemy as sa

revision = "a2c6e8f1b4d0"
down_revision = "91f5c2d8e4a7"
branch_labels = None
depends_on = None

def upgrade() -> None:
    with op.batch_alter_table("drafts") as batch_op:
        batch_op.add_column(sa.Column("subject", sa.String(length=200), nullable=False, server_default="[Subject]"))

def downgrade() -> None:
    with op.batch_alter_table("drafts") as batch_op:
        batch_op.drop_column("subject")
