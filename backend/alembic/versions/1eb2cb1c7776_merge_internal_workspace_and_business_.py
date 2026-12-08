"""merge internal workspace and business verification

Revision ID: 1eb2cb1c7776
Revises: c8f3a5b2d610, e74a0d5c19b2
Create Date: 2026-12-08 16:48:11.055105

"""
from alembic import op
import sqlalchemy as sa


revision = '1eb2cb1c7776'
down_revision = ('c8f3a5b2d610', 'e74a0d5c19b2')
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
