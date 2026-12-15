"""Initial schema placeholder (runtime uses Base.metadata.create_all; Alembic tracks Postgres prod).

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-14
"""

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Full schema creation is managed via SQLAlchemy Base.metadata or `alembic revision --autogenerate`.
    pass


def downgrade() -> None:
    pass
