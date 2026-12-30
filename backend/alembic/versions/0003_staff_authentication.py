"""Staff authentication, session revocation and verified enquiry operators.

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "users",
        sa.Column(
            "can_manage_enquiries", sa.Boolean(), server_default="0", nullable=False
        ),
    )
    op.add_column(
        "admission_enquiries",
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
    )
    op.add_column(
        "enquiry_events", sa.Column("actor_user_id", sa.Integer(), nullable=True)
    )
    op.create_foreign_key(
        "fk_enquiry_event_actor",
        "enquiry_events",
        "users",
        ["actor_user_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_table(
        "staff_sessions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("refresh_hash", sa.String(64), unique=True, nullable=False),
        sa.Column("csrf_hash", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("revoked_at", sa.DateTime()),
    )
    op.create_index("ix_staff_sessions_user_id", "staff_sessions", ["user_id"])
    op.create_index("ix_staff_sessions_expires_at", "staff_sessions", ["expires_at"])
    op.create_table(
        "used_refresh_tokens",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column(
            "session_id",
            sa.String(36),
            sa.ForeignKey("staff_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("consumed_at", sa.DateTime(), nullable=False),
    )
    op.create_index(
        "ix_used_refresh_tokens_session_id", "used_refresh_tokens", ["session_id"]
    )
    op.create_table(
        "auth_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")
        ),
        sa.Column("session_id", sa.String(36)),
        sa.Column("action", sa.String(48), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_auth_events_user_id", "auth_events", ["user_id"])
    op.create_table(
        "auth_rate_buckets",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("window", sa.Integer(), primary_key=True),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
    )
    op.create_index(
        "ix_auth_rate_buckets_expires_at", "auth_rate_buckets", ["expires_at"]
    )


def downgrade():
    for table in (
        "auth_rate_buckets",
        "auth_events",
        "used_refresh_tokens",
        "staff_sessions",
    ):
        op.drop_table(table)
    op.drop_constraint("fk_enquiry_event_actor", "enquiry_events", type_="foreignkey")
    op.drop_column("enquiry_events", "actor_user_id")
    op.drop_column("admission_enquiries", "version")
    op.drop_column("users", "can_manage_enquiries")
