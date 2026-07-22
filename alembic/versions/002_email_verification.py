#!/usr/bin/env python3
"""Add email verification tokens and password reset tokens to user model."""
from alembic import op
import sqlalchemy as sa

revision = "002_email_verification"
down_revision = "001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.text("false")))
    op.add_column("users", sa.Column("verify_token", sa.String(128), nullable=True))
    op.add_column("users", sa.Column("reset_token", sa.String(128), nullable=True))
    op.add_column("users", sa.Column("reset_token_expires", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "reset_token_expires")
    op.drop_column("users", "reset_token")
    op.drop_column("users", "verify_token")
    op.drop_column("users", "is_verified")
