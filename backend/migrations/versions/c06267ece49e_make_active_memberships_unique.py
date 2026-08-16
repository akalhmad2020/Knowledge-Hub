"""make active memberships unique

Revision ID: c06267ece49e
Revises: ac64f56fa12a
Create Date: 2026-08-14
"""

from alembic import op


# revision identifiers, used by Alembic.
revision: str = "c06267ece49e"
down_revision: str | None = "ac64f56fa12a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint(
        "uq_memberships_tenant_user",
        "memberships",
        type_="unique",
    )

    op.create_index(
        "uq_memberships_active_tenant_user",
        "memberships",
        ["tenant_id", "user_id"],
        unique=True,
        postgresql_where="deleted_at IS NULL",
    )


def downgrade() -> None:
    op.drop_index(
        "uq_memberships_active_tenant_user",
        table_name="memberships",
    )

    op.create_unique_constraint(
        "uq_memberships_tenant_user",
        "memberships",
        ["tenant_id", "user_id"],
    )