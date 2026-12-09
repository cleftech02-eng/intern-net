"""drop legacy login links

Magic-link login (login_tokens) and users.email_verification_token were replaced
by the 6-digit codes stored in verification_codes. No model or endpoint reads
them any more, so the database kept two objects the code cannot use.

Revision ID: d1b7c4e9f2a3
Revises: c3f8a1d24e70
Create Date: 2026-12-08 10:12:44.000000
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = 'd1b7c4e9f2a3'
down_revision = 'c3f8a1d24e70'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_index(op.f('ix_login_tokens_user_id'), table_name='login_tokens')
    op.drop_index(op.f('ix_login_tokens_token_hash'), table_name='login_tokens')
    op.drop_table('login_tokens')
    op.drop_column('users', 'email_verification_token')


def downgrade() -> None:
    op.add_column(
        'users',
        sa.Column('email_verification_token', sa.String(length=120), nullable=True),
    )
    op.create_table('login_tokens',
    sa.Column('user_id', sa.String(length=36), nullable=False),
    sa.Column('token_hash', sa.String(length=64), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('used_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_login_tokens_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_login_tokens'))
    )
    op.create_index(op.f('ix_login_tokens_token_hash'), 'login_tokens', ['token_hash'], unique=True)
    op.create_index(op.f('ix_login_tokens_user_id'), 'login_tokens', ['user_id'], unique=False)
