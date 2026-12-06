"""drift_finding table (BACKEND-B6 reconcile)

Revision ID: 0002_drift_finding
Revises: 0001_initial
Create Date: 2026-12-06

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002_drift_finding"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "drift_finding",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("node_id", sa.Uuid(), nullable=False),
        sa.Column("capability", sa.String(length=32), nullable=False),
        sa.Column("field", sa.String(length=255), nullable=False),
        sa.Column("desired", sa.JSON(), nullable=False),
        sa.Column("actual", sa.JSON(), nullable=False),
        sa.Column("severity", sa.String(length=32), nullable=False),
        sa.Column("detected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["node_id"], ["managed_node.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_drift_finding_node_id", "drift_finding", ["node_id"])
    op.create_index("ix_drift_finding_severity", "drift_finding", ["severity"])


def downgrade() -> None:
    op.drop_index("ix_drift_finding_severity", table_name="drift_finding")
    op.drop_index("ix_drift_finding_node_id", table_name="drift_finding")
    op.drop_table("drift_finding")
