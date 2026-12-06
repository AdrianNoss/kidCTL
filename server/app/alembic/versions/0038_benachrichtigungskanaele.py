"""Benachrichtigungskanäle (ntfy, Matrix, Webhook) je Elternteil

Neue Tabelle; bestehende Daten bleiben unverändert.

Revision: 0038
Vorgänger: 0037 (nintendo_steuern)
Erstellt: 2026-12-06
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = '0038'
down_revision = '0037'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('notify_channel',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('parent_id', sa.Integer(), nullable=False),
    sa.Column('kind', sa.String(length=16), nullable=False),
    sa.Column('label', sa.Text(), nullable=False),    # Sealed
    sa.Column('config', sa.Text(), nullable=False),   # Sealed (JSON mit Zugangsdaten)
    sa.Column('groups', sa.String(length=64), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('last_ok_at', sa.DateTime(), nullable=True),
    sa.Column('last_error', sa.String(length=32), nullable=False),
    sa.Column('last_error_at', sa.DateTime(), nullable=True),
    sa.Column('failing_since', sa.DateTime(), nullable=True),
    sa.Column('disabled_at', sa.DateTime(), nullable=True),
    sa.Column('family_id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['family_id'], ['family.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['parent_id'], ['parent.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_notify_channel_family_id'), 'notify_channel', ['family_id'], unique=False)
    op.create_index(op.f('ix_notify_channel_parent_id'), 'notify_channel', ['parent_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_notify_channel_parent_id'), table_name='notify_channel')
    op.drop_index(op.f('ix_notify_channel_family_id'), table_name='notify_channel')
    op.drop_table('notify_channel')
