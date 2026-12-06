"""initial schema: managed_node, node_relationship, provisioning_request, request_step

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-06

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "managed_node",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("vendor", sa.String(length=255), nullable=False),
        sa.Column("model", sa.String(length=255), nullable=False),
        sa.Column("tenant_id", sa.String(length=255), nullable=False),
        sa.Column("mgmt_endpoint", sa.String(length=1024), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("capabilities", sa.JSON(), nullable=False),
        sa.Column("labels", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_managed_node_tenant_id", "managed_node", ["tenant_id"])

    op.create_table(
        "node_relationship",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("from_node_id", sa.Uuid(), nullable=False),
        sa.Column("to_node_id", sa.Uuid(), nullable=False),
        sa.Column("relationship_type", sa.String(length=32), nullable=False),
        sa.Column("metadata", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["from_node_id"], ["managed_node.id"]),
        sa.ForeignKeyConstraint(["to_node_id"], ["managed_node.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_node_relationship_from_node_id", "node_relationship", ["from_node_id"])
    op.create_index("ix_node_relationship_to_node_id", "node_relationship", ["to_node_id"])

    op.create_table(
        "provisioning_request",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.String(length=255), nullable=False),
        sa.Column("requester", sa.String(length=255), nullable=False),
        sa.Column("capability", sa.String(length=32), nullable=False),
        sa.Column("vendor", sa.String(length=255), nullable=False),
        sa.Column("action", sa.String(length=255), nullable=False),
        sa.Column("intent", sa.JSON(), nullable=False),
        sa.Column("state", sa.String(length=32), nullable=False),
        sa.Column("idempotency_key", sa.String(length=255), nullable=False),
        sa.Column("model_version", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_index("ix_provisioning_request_tenant_id", "provisioning_request", ["tenant_id"])
    op.create_index("ix_provisioning_request_state", "provisioning_request", ["state"])
    op.create_index(
        "ix_provisioning_request_idempotency_key",
        "provisioning_request",
        ["idempotency_key"],
    )

    op.create_table(
        "request_step",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("step_name", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("detail", sa.JSON(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["request_id"], ["provisioning_request.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_request_step_request_id", "request_step", ["request_id"])


def downgrade() -> None:
    op.drop_index("ix_request_step_request_id", table_name="request_step")
    op.drop_table("request_step")
    op.drop_index("ix_provisioning_request_idempotency_key", table_name="provisioning_request")
    op.drop_index("ix_provisioning_request_state", table_name="provisioning_request")
    op.drop_index("ix_provisioning_request_tenant_id", table_name="provisioning_request")
    op.drop_table("provisioning_request")
    op.drop_index("ix_node_relationship_to_node_id", table_name="node_relationship")
    op.drop_index("ix_node_relationship_from_node_id", table_name="node_relationship")
    op.drop_table("node_relationship")
    op.drop_index("ix_managed_node_tenant_id", table_name="managed_node")
    op.drop_table("managed_node")
