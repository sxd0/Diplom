"""Add shared admission budget and durable request counters."""

import sqlalchemy as sa

from alembic import op

revision = "91caeec2d127"
down_revision = "6d2ac61ee47f"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "ai_daily_usage", sa.Column("requests", sa.Integer(), nullable=False, server_default="0")
    )
    op.create_table(
        "ai_global_daily_usage",
        sa.Column("day", sa.String(10), primary_key=True),
        sa.Column("requests", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("reserved", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("used", sa.Integer(), nullable=False, server_default="0"),
    )

    op.execute(
        "INSERT INTO ai_global_daily_usage(day,requests,reserved,used) SELECT day,SUM(requests),SUM(reserved),SUM(used) FROM ai_daily_usage GROUP BY day"
    )

    analyses = sa.table(
        "analyses",
        sa.column("id", sa.String()),
        sa.column("status", sa.String()),
        sa.column("data", sa.JSON()),
    )
    connection = op.get_bind()
    for row in connection.execute(
        sa.select(analyses.c.id, analyses.c.data).where(
            analyses.c.status.in_(["queued", "processing"])
        )
    ):
        payload = row.data
        if payload.get("reserved_tokens", 0) and payload.get("budget_day"):
            connection.execute(
                analyses.update()
                .where(analyses.c.id == row.id)
                .values(data={**payload, "global_budget": True})
            )


def downgrade():
    op.drop_table("ai_global_daily_usage")
    with op.batch_alter_table("ai_daily_usage") as batch:
        batch.drop_column("requests")
