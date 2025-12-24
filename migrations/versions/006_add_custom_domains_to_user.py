"""Add custom_domains column to user table

Revision ID: 006
Revises: 
Create Date: 2025-12-08

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '006'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add custom_domains JSON column to user table."""
    # Add custom_domains column with default empty array
    op.add_column('user', sa.Column('custom_domains', sa.JSON(), nullable=False, server_default='[]'))


def downgrade() -> None:
    """Remove custom_domains column from user table."""
    op.drop_column('user', 'custom_domains')
