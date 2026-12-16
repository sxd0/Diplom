"""Replace persistent sessions with JWT; add analysis admission accounting.

Existing user, resume, version, vacancy and application rows are preserved.
Dropping sessions intentionally signs browsers out. Downgrade recreates an empty
sessions table: previously issued credentials cannot be restored.
"""

import sqlalchemy as sa

from alembic import op

revision = "6d2ac61ee47f"
down_revision = "35a823e4c8db"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_table("sessions")
    with op.batch_alter_table("analyses") as batch:
        batch.add_column(sa.Column("cache_key", sa.String(64), nullable=True))
        batch.create_unique_constraint("uq_analyses_cache_key", ["cache_key"])
    op.create_table(
        "ai_daily_usage",
        sa.Column(
            "owner_id",
            sa.String(36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("day", sa.String(10), primary_key=True),
        sa.Column("reserved", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("used", sa.Integer(), nullable=False, server_default="0"),
    )


def downgrade():
    op.drop_table("ai_daily_usage")
    with op.batch_alter_table("analyses") as batch:
        batch.drop_constraint("uq_analyses_cache_key", type_="unique")
        batch.drop_column("cache_key")
    op.create_table(
        "sessions",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column(
            "user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("expires_at", sa.String(40), nullable=False),
    )
    op.create_index("ix_sessions_user_id", "sessions", ["user_id"])
