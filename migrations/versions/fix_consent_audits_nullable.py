"""Fix consent_audits granted_at nullable constraint.

Revision ID: fix_consent_audits_nullable
Revises: aa5dfe5404ab
Create Date: 2026-03-27

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import sqlite

# revision identifiers, used by Alembic.
revision: str = 'fix_consent_audits_nullable'
down_revision: Union[str, Sequence[str], None] = 'aa5dfe5404ab'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Make granted_at nullable in consent_audits table."""
    # SQLite doesn't support ALTER COLUMN, so we need to recreate the table
    op.execute("""
        CREATE TABLE consent_audits_new (
            id BLOB NOT NULL PRIMARY KEY,
            user_id VARCHAR(255) NOT NULL,
            purpose VARCHAR(64) NOT NULL,
            status VARCHAR(20) NOT NULL,
            granted_at DATETIME,
            expires_at DATETIME,
            ip_address VARCHAR(45),
            audit_hash VARCHAR(64) NOT NULL
        )
    """)
    
    # Copy data from old table
    op.execute("""
        INSERT INTO consent_audits_new 
        SELECT * FROM consent_audits
    """)
    
    # Drop old table
    op.execute("DROP TABLE consent_audits")
    
    # Rename new table
    op.execute("ALTER TABLE consent_audits_new RENAME TO consent_audits")
    
    # Recreate indexes
    op.execute("CREATE INDEX ix_consent_audits_purpose ON consent_audits (purpose)")
    op.execute("CREATE INDEX ix_consent_audits_status ON consent_audits (status)")
    op.execute("CREATE INDEX ix_consent_audits_user_id ON consent_audits (user_id)")


def downgrade() -> None:
    """Revert granted_at to NOT NULL."""
    pass  # Cannot safely revert without data loss
