"""Newsletter: Fortschritt des Versands (letzte versorgte Familie), damit er nach einem Neustart weiterläuft

Hängt ein Versand aus der Zeit davor auf „sending“, ist sein Fortschritt unbekannt: als „sent“ abschließen statt allen
Familien noch einmal zu schreiben.

Revision: 0040
Vorgänger: 0039 (familienpause)
Erstellt: 2027-01-01
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = '0040'
down_revision = '0039'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('newsletter', sa.Column('last_family_id', sa.Integer(), server_default=sa.text('0'), nullable=False))
    op.execute("UPDATE newsletter SET status = 'sent' WHERE status = 'sending'")


def downgrade() -> None:
    op.drop_column('newsletter', 'last_family_id')
