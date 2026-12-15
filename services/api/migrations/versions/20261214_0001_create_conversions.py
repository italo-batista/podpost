"""Create conversion metadata table.

Revision ID: 20261214_0001
Revises:
Create Date: 2026-12-14
"""

import sqlalchemy as sa
from alembic import op

revision = "20261214_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "conversions",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("deployment_id", sa.String(length=63), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.Column("config_version", sa.String(length=128), nullable=False),
        sa.Column("progress_stage", sa.String(length=64), nullable=False),
        sa.Column("progress_percent", sa.Integer(), nullable=True),
        sa.Column("source_filename", sa.String(length=255), nullable=False),
        sa.Column("source_size_bytes", sa.Integer(), nullable=False),
        sa.Column("source_media_type", sa.String(length=64), nullable=False),
        sa.Column("source_object_ref", sa.String(length=512), nullable=False),
        sa.Column("audio_object_ref", sa.String(length=512), nullable=True),
        sa.Column("audio_size_bytes", sa.Integer(), nullable=True),
        sa.Column("failure_code", sa.String(length=64), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("checksum", sa.String(length=128), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_conversions_deployment_id", "conversions", ["deployment_id"])
    op.create_index("ix_conversions_created_at", "conversions", ["created_at"])
    op.create_index("ix_conversions_state", "conversions", ["state"])
    op.create_index("ix_conversions_expires_at", "conversions", ["expires_at"])
    op.create_table(
        "request_rate_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("deployment_id", sa.String(length=63), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_request_rate_events_deployment_id",
        "request_rate_events",
        ["deployment_id"],
    )
    op.create_index(
        "ix_request_rate_events_created_at",
        "request_rate_events",
        ["created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_request_rate_events_created_at", table_name="request_rate_events")
    op.drop_index("ix_request_rate_events_deployment_id", table_name="request_rate_events")
    op.drop_table("request_rate_events")
    op.drop_index("ix_conversions_expires_at", table_name="conversions")
    op.drop_index("ix_conversions_state", table_name="conversions")
    op.drop_index("ix_conversions_created_at", table_name="conversions")
    op.drop_index("ix_conversions_deployment_id", table_name="conversions")
    op.drop_table("conversions")
