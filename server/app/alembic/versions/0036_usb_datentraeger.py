"""USB-Datenträger: Sperre je Kind, gesehene/erlaubte Datenträger je Familie

Bestehende Kinder: Sperre aus (``server_default false``); neue Kinder legt die App mit Sperre an.

Revision: 0036
Vorgänger: 0035 (vertrauensmodus)
Erstellt: 2026-11-30
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = '0036'
down_revision = '0035'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('child', sa.Column('usb_block', sa.Boolean(), server_default=sa.text('false'), nullable=False))
    op.create_table('media_device',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('serial', sa.String(length=128), nullable=False),
    sa.Column('kind', sa.String(length=16), nullable=False),
    sa.Column('vendor', sa.String(length=64), nullable=False),
    sa.Column('model', sa.String(length=128), nullable=False),
    sa.Column('size_bytes', sa.BigInteger(), nullable=False),
    sa.Column('allowed', sa.Boolean(), nullable=False),
    sa.Column('first_seen', sa.DateTime(), nullable=False),
    sa.Column('last_seen', sa.DateTime(), nullable=False),
    sa.Column('last_device_id', sa.Integer(), nullable=True),
    sa.Column('family_id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['family_id'], ['family.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['last_device_id'], ['device.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('family_id', 'serial')
    )
    op.create_index(op.f('ix_media_device_family_id'), 'media_device', ['family_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_media_device_family_id'), table_name='media_device')
    op.drop_table('media_device')
    op.drop_column('child', 'usb_block')
