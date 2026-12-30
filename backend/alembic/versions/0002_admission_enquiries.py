"""Add independent admission enquiries, history and shared rate counters.

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "admission_enquiries",
        sa.Column("reference", sa.String(36), primary_key=True),
        sa.Column("submission_key", sa.String(36), nullable=False, unique=True),
        sa.Column("payload_hash", sa.String(64), nullable=False),
        sa.Column("contact_name", sa.String(100), nullable=False),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("phone", sa.String(20)),
        sa.Column("preferred_branch", sa.String(40), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("consent_version", sa.String(32), nullable=False),
        sa.Column("consent_at", sa.DateTime(), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "status IN ('new','contacted','trial_scheduled','trial_completed','closed')",
            name="ck_enquiry_status",
        ),
    )
    op.create_index(
        "ix_enquiry_status_created", "admission_enquiries", ["status", "created_at"]
    )
    op.create_table(
        "enquiry_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "enquiry_reference",
            sa.String(36),
            sa.ForeignKey("admission_enquiries.reference", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("actor", sa.String(100), nullable=False),
        sa.Column("previous_status", sa.String(24)),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index(
        "ix_enquiry_events_enquiry_reference", "enquiry_events", ["enquiry_reference"]
    )
    op.create_table(
        "enquiry_rate_buckets",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("window", sa.Integer(), primary_key=True),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
    )
    op.create_index(
        "ix_enquiry_rate_buckets_expires_at", "enquiry_rate_buckets", ["expires_at"]
    )


def downgrade():
    op.drop_table("enquiry_rate_buckets")
    op.drop_table("enquiry_events")
    op.drop_table("admission_enquiries")
