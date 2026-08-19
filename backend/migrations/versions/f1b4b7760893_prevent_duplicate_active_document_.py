"""prevent duplicate active document processing jobs

Revision ID: f1b4b7760893
Revises: c06267ece49e
Create Date: 2026-08-17 15:20:07.644067

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "f1b4b7760893"
down_revision: Union[str, Sequence[str], None] = "c06267ece49e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Prevent multiple active processing jobs for the same document."""

    op.create_index(
        "uq_document_processing_jobs_active_document",
        "document_processing_jobs",
        ["document_id"],
        unique=True,
        postgresql_where=sa.text(
            "status IN ('pending', 'processing')"
        ),
    )


def downgrade() -> None:
    """Remove the active processing job uniqueness constraint."""

    op.drop_index(
        "uq_document_processing_jobs_active_document",
        table_name="document_processing_jobs",
    )