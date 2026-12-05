"""Nintendo Phase 2: Spielzeit-Einstellungen je Konsole, Schalter „von kidCTL steuern“, Sicherung, Schreibfehler

Bestehende Konsolen: nicht gesteuert (``control`` false), Einstellungen leer bis zum nächsten Abruf.

Revision: 0037
Vorgänger: 0036 (usb_datentraeger)
Erstellt: 2026-12-05
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = '0037'
down_revision = '0036'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('nintendo_console', sa.Column('timer_mode', sa.String(length=32), server_default='', nullable=False))
    op.add_column('nintendo_console', sa.Column('restriction_mode', sa.String(length=32), server_default='', nullable=False))
    op.add_column('nintendo_console', sa.Column('daily_limit', sa.Integer(), nullable=True))
    op.add_column('nintendo_console', sa.Column('extra_active', sa.Boolean(), server_default=sa.text('false'), nullable=False))
    op.add_column('nintendo_console', sa.Column('control', sa.Boolean(), server_default=sa.text('false'), nullable=False))
    op.add_column('nintendo_console', sa.Column('backup', sa.String(length=200), nullable=True))
    op.add_column('nintendo_console', sa.Column('write_error', sa.String(length=64), server_default='', nullable=False))


def downgrade() -> None:
    op.drop_column('nintendo_console', 'write_error')
    op.drop_column('nintendo_console', 'backup')
    op.drop_column('nintendo_console', 'control')
    op.drop_column('nintendo_console', 'extra_active')
    op.drop_column('nintendo_console', 'daily_limit')
    op.drop_column('nintendo_console', 'restriction_mode')
    op.drop_column('nintendo_console', 'timer_mode')
