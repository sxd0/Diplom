"""Record explicit user acceptance when hh integration is enabled."""

import sqlalchemy as sa

from alembic import op

revision = "c73910db27ae"
down_revision = "91caeec2d127"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("hh_agreement_at", sa.String(40), nullable=True))
    op.add_column("users", sa.Column("hh_agreement_version", sa.String(80), nullable=True))


def downgrade():
    op.drop_column("users", "hh_agreement_version")
    op.drop_column("users", "hh_agreement_at")
