"""Add per-user PIN credentials for quick time punches.

Revision ID: 0008_quick_punch_pin
Revises: 0007_monthly_email
"""
from alembic import op
import sqlalchemy as sa

revision = "0008_quick_punch_pin"
down_revision = "0007_monthly_email"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "usuarios", sa.Column("pin_ponto_hash", sa.String(length=255), nullable=True)
    )
    op.add_column(
        "usuarios",
        sa.Column(
            "pin_ponto_falhas",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )
    op.add_column(
        "usuarios",
        sa.Column("pin_ponto_bloqueado_ate", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("usuarios", "pin_ponto_bloqueado_ate")
    op.drop_column("usuarios", "pin_ponto_falhas")
    op.drop_column("usuarios", "pin_ponto_hash")
