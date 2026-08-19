"""make active knowledge base names unique

Revision ID: a27d48ae7845
Revises: a0bbff7f22ca
"""

from alembic import op


# revision identifiers, used by Alembic.
revision = "a27d48ae7845"
down_revision = "a0bbff7f22ca"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint(
        "uq_knowledge_bases_tenant_name",
        "knowledge_bases",
        type_="unique",
    )

    op.create_index(
        "uq_knowledge_bases_active_tenant_name",
        "knowledge_bases",
        ["tenant_id", "name"],
        unique=True,
        postgresql_where="deleted_at IS NULL",
    )


def downgrade() -> None:
    op.drop_index(
        "uq_knowledge_bases_active_tenant_name",
        table_name="knowledge_bases",
    )

    op.create_unique_constraint(
        "uq_knowledge_bases_tenant_name",
        "knowledge_bases",
        ["tenant_id", "name"],
    )