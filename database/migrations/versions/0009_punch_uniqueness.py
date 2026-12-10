"""Prevent duplicate punches from the same account at the same timestamp.

Revision ID: 0009_punch_uniqueness
Revises: 0008_quick_punch_pin
"""
from alembic import op


revision = "0009_punch_uniqueness"
down_revision = "0008_quick_punch_pin"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT usuario_id, data_hora
                FROM registros_ponto
                GROUP BY usuario_id, data_hora
                HAVING COUNT(*) > 1
            ) THEN
                RAISE EXCEPTION 'registros_ponto contains duplicate account/timestamp rows';
            END IF;
        END $$;
        """
    )
    op.create_unique_constraint(
        "uq_registros_ponto_usuario_horario",
        "registros_ponto",
        ["usuario_id", "data_hora"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_registros_ponto_usuario_horario",
        "registros_ponto",
        type_="unique",
    )
