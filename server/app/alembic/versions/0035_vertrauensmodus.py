"""Vertrauensmodus (K13): Schalter und Notbremse je Kind, gemeldete Überziehungen je Kind/Tag/Grenze

Bestehende Kinder: Vertrauensmodus aus (``server_default false``), keine Notbremse.

Revision: 0035
Vorgänger: 0034 (aufgaben)
Erstellt: 2026-11-30
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = '0035'
down_revision = '0034'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('child', sa.Column('trust_mode', sa.Boolean(), server_default=sa.text('false'), nullable=False))
    op.add_column('child', sa.Column('trust_cap_minutes', sa.Integer(), nullable=True))
    op.create_table('trust_notice',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('child_id', sa.Integer(), nullable=False),
    sa.Column('day', sa.Date(), nullable=False),
    sa.Column('key', sa.String(length=512), nullable=False),
    sa.Column('level', sa.Integer(), nullable=False),
    sa.Column('family_id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['child_id'], ['child.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['family_id'], ['family.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('child_id', 'day', 'key')
    )
    op.create_index(op.f('ix_trust_notice_child_id'), 'trust_notice', ['child_id'], unique=False)
    op.create_index(op.f('ix_trust_notice_family_id'), 'trust_notice', ['family_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_trust_notice_family_id'), table_name='trust_notice')
    op.drop_index(op.f('ix_trust_notice_child_id'), table_name='trust_notice')
    op.drop_table('trust_notice')
    op.drop_column('child', 'trust_cap_minutes')
    op.drop_column('child', 'trust_mode')
