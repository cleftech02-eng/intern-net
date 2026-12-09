"""add users.google_id

Google sign-in stores the Google subject id on the account, but the column was
never added, so the first Google sign-up raised TypeError and existing accounts
silently lost the link.

Revision ID: e5c2a7b81f04
Revises: d1b7c4e9f2a3
Create Date: 2026-12-08 11:05:18.000000
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = 'e5c2a7b81f04'
down_revision = 'd1b7c4e9f2a3'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('users', sa.Column('google_id', sa.String(length=128), nullable=True))
    op.create_index(op.f('ix_users_google_id'), 'users', ['google_id'], unique=True)


def downgrade() -> None:
    op.drop_index(op.f('ix_users_google_id'), table_name='users')
    op.drop_column('users', 'google_id')
