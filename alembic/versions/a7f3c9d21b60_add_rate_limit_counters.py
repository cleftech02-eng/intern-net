"""add rate_limit_counters

The rate limiter counted hits in a process-local dict before this revision, so
each Render worker kept its own limit and a restart cleared it. The counters
now live in the database and are updated atomically.

Revision ID: a7f3c9d21b60
Revises: e5c2a7b81f04
Create Date: 2026-12-09 08:20:00.000000
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = 'a7f3c9d21b60'
down_revision = 'e5c2a7b81f04'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'rate_limit_counters',
        sa.Column('key', sa.String(length=200), nullable=False),
        sa.Column('window_start', sa.BigInteger(), nullable=False),
        sa.Column('hits', sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint('key', 'window_start', name=op.f('pk_rate_limit_counters')),
    )


def downgrade() -> None:
    op.drop_table('rate_limit_counters')
