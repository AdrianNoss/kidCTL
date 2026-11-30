"""Aufgaben → Zeit verdienen (K6): Aufgaben je Familie mit Zuweisung, Obergrenze je Kind, Felder für chore_done

Neue Tabellen und nullbare Spalten; bestehende Zeilen bleiben unverändert (keine Obergrenze, keine Aufgabe).

Revision: 0034
Vorgänger: 0033 (nintendo_stand)
Erstellt: 2026-11-30
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = '0034'
down_revision = '0033'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('chore',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.Text(), nullable=False),   # Sealed (verschlüsselt)
    sa.Column('minutes', sa.Integer(), nullable=False),
    sa.Column('games', sa.Boolean(), nullable=False),
    sa.Column('per_day', sa.Integer(), nullable=False),
    sa.Column('archived_at', sa.DateTime(), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('family_id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['family_id'], ['family.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_chore_family_id'), 'chore', ['family_id'], unique=False)
    op.create_table('chore_child',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('chore_id', sa.Integer(), nullable=False),
    sa.Column('child_id', sa.Integer(), nullable=False),
    sa.Column('family_id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['child_id'], ['child.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['chore_id'], ['chore.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['family_id'], ['family.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('chore_id', 'child_id')
    )
    op.create_index(op.f('ix_chore_child_child_id'), 'chore_child', ['child_id'], unique=False)
    op.create_index(op.f('ix_chore_child_chore_id'), 'chore_child', ['chore_id'], unique=False)
    op.create_index(op.f('ix_chore_child_family_id'), 'chore_child', ['family_id'], unique=False)
    op.add_column('child', sa.Column('chore_cap_minutes', sa.Integer(), nullable=True))
    op.add_column('message', sa.Column('chore_id', sa.Integer(), nullable=True))
    op.add_column('message', sa.Column('chore_name', sa.Text(), nullable=True))   # Sealed
    op.add_column('message', sa.Column('chore_games', sa.Boolean(), nullable=True))
    op.add_column('message', sa.Column('credit_day', sa.Date(), nullable=True))
    op.add_column('message', sa.Column('credit_capped', sa.Boolean(), nullable=True))
    op.create_index(op.f('ix_message_chore_id'), 'message', ['chore_id'], unique=False)
    op.create_foreign_key('message_chore_id_fkey', 'message', 'chore', ['chore_id'], ['id'], ondelete='SET NULL')


def downgrade() -> None:
    op.drop_constraint('message_chore_id_fkey', 'message', type_='foreignkey')
    op.drop_index(op.f('ix_message_chore_id'), table_name='message')
    op.drop_column('message', 'credit_capped')
    op.drop_column('message', 'credit_day')
    op.drop_column('message', 'chore_games')
    op.drop_column('message', 'chore_name')
    op.drop_column('message', 'chore_id')
    op.drop_column('child', 'chore_cap_minutes')
    op.drop_index(op.f('ix_chore_child_family_id'), table_name='chore_child')
    op.drop_index(op.f('ix_chore_child_chore_id'), table_name='chore_child')
    op.drop_index(op.f('ix_chore_child_child_id'), table_name='chore_child')
    op.drop_table('chore_child')
    op.drop_index(op.f('ix_chore_family_id'), table_name='chore')
    op.drop_table('chore')
