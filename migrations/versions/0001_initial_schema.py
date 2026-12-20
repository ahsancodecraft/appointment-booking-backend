"""Create user, availability, and appointment tables.

Revision ID: 0001_initial
Revises:
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None

user_role = sa.Enum("CLIENT", "PROVIDER", name="user_role")
appointment_status = sa.Enum("BOOKED", "CANCELLED", name="appointment_status")


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("role", user_role, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "availability_rules",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("provider_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("weekday", sa.Integer(), nullable=False),
        sa.Column("starts_at", sa.Time(), nullable=False),
        sa.Column("ends_at", sa.Time(), nullable=False),
        sa.CheckConstraint("weekday >= 0 AND weekday <= 6", name="ck_availability_weekday"),
        sa.CheckConstraint("starts_at < ends_at", name="ck_availability_time_range"),
        sa.UniqueConstraint("provider_id", "weekday", "starts_at", "ends_at", name="uq_availability_window"),
    )
    op.create_index("ix_availability_rules_provider_id", "availability_rules", ["provider_id"])

    op.create_table(
        "appointments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("provider_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("client_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", appointment_status, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("starts_at < ends_at", name="ck_appointment_time_range"),
    )
    op.create_index("ix_appointments_provider_schedule", "appointments", ["provider_id", "starts_at", "ends_at"])
    op.create_index("ix_appointments_client_schedule", "appointments", ["client_id", "starts_at"])


def downgrade() -> None:
    op.drop_index("ix_appointments_client_schedule", table_name="appointments")
    op.drop_index("ix_appointments_provider_schedule", table_name="appointments")
    op.drop_table("appointments")
    op.drop_index("ix_availability_rules_provider_id", table_name="availability_rules")
    op.drop_table("availability_rules")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
    appointment_status.drop(op.get_bind(), checkfirst=True)
    user_role.drop(op.get_bind(), checkfirst=True)
