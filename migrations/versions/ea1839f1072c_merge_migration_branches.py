"""Merge migration branches

Revision ID: ea1839f1072c
Revises: a1b2c3d4e5f6, fix_consent_audits_nullable
Create Date: 2026-04-04 12:18:31.402219

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'ea1839f1072c'
down_revision: Union[str, Sequence[str], None] = ('a1b2c3d4e5f6', 'fix_consent_audits_nullable')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
