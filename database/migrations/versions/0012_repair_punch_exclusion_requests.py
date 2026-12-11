"""Repair punch-exclusion constraints.

Revision ID: 0012_repair_punch_exclusion_requests
Revises: 0011_punch_exclusion_requests
"""
from alembic import op


revision = "0012_repair_punch_exclusion_requests"
down_revision = "0011_punch_exclusion_requests"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE solicitacoes_ajuste_ponto
        DROP CONSTRAINT IF EXISTS ck_solicitacoes_ajuste_operacao
        """
    )
    op.execute(
        """
        ALTER TABLE solicitacoes_ajuste_ponto
        ADD CONSTRAINT ck_solicitacoes_ajuste_operacao
        CHECK (operacao IN ('correcao', 'inclusao', 'exclusao'))
        """
    )
    op.execute(
        """
        ALTER TABLE solicitacoes_ajuste_ponto
        DROP CONSTRAINT IF EXISTS ck_solicitacoes_ajuste_registro
        """
    )
    op.execute(
        """
        ALTER TABLE solicitacoes_ajuste_ponto
        ADD CONSTRAINT ck_solicitacoes_ajuste_registro
        CHECK (
            (operacao = 'inclusao' AND registro_ponto_id IS NULL)
            OR (operacao = 'correcao' AND registro_ponto_id IS NOT NULL)
            OR (operacao = 'exclusao')
        )
        """
    )
    op.execute(
        """
        ALTER TABLE solicitacoes_ajuste_ponto
        DROP CONSTRAINT IF EXISTS fk_solicitacoes_registro_do_usuario
        """
    )
    op.execute(
        """
        ALTER TABLE solicitacoes_ajuste_ponto
        ADD CONSTRAINT fk_solicitacoes_registro_do_usuario
        FOREIGN KEY (registro_ponto_id, usuario_id)
        REFERENCES registros_ponto (id, usuario_id)
        ON DELETE SET NULL
        """
    )


def downgrade() -> None:
    op.execute(
        """
        ALTER TABLE solicitacoes_ajuste_ponto
        DROP CONSTRAINT IF EXISTS ck_solicitacoes_ajuste_operacao
        """
    )
    op.execute(
        """
        ALTER TABLE solicitacoes_ajuste_ponto
        ADD CONSTRAINT ck_solicitacoes_ajuste_operacao
        CHECK (operacao IN ('correcao', 'inclusao'))
        """
    )
    op.execute(
        """
        ALTER TABLE solicitacoes_ajuste_ponto
        DROP CONSTRAINT IF EXISTS ck_solicitacoes_ajuste_registro
        """
    )
    op.execute(
        """
        ALTER TABLE solicitacoes_ajuste_ponto
        ADD CONSTRAINT ck_solicitacoes_ajuste_registro
        CHECK (
            (operacao = 'inclusao' AND registro_ponto_id IS NULL)
            OR (operacao = 'correcao' AND registro_ponto_id IS NOT NULL)
        )
        """
    )
