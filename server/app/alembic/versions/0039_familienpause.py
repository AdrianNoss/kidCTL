"""Familienpause: eigene Sperre je Kind neben „Jetzt sperren“ (Ende, Vorwarnzeit, erlaubte Programme)

Bestehende Kinder: keine Pause.

Revision: 0039
Vorgänger: 0038 (benachrichtigungskanaele)
Erstellt: 2026-12-30
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = '0039'
down_revision = '0038'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('child', sa.Column('pause_active', sa.Boolean(), server_default=sa.text('false'), nullable=False))
    op.add_column('child', sa.Column('pause_until', sa.DateTime(), nullable=True))
    op.add_column('child', sa.Column('pause_grace_minutes', sa.Integer(), server_default=sa.text('1'), nullable=False))
    op.add_column('child', sa.Column('pause_free_apps', sa.Boolean(), server_default=sa.text('false'), nullable=False))


def downgrade() -> None:
    op.drop_column('child', 'pause_free_apps')
    op.drop_column('child', 'pause_grace_minutes')
    op.drop_column('child', 'pause_until')
    op.drop_column('child', 'pause_active')
