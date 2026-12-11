"""Allow punch-exclusion requests.

Revision ID: 0011_punch_exclusion_requests
Revises: 0010_work_locations
"""
from alembic import op
import sqlalchemy as sa


revision = "0011_punch_exclusion_requests"
down_revision = "0010_work_locations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("solicitacoes_ajuste_ponto") as batch_op:
        batch_op.drop_constraint(
            "ck_solicitacoes_ajuste_operacao",
            type_="check",
        )
        batch_op.create_check_constraint(
            "ck_solicitacoes_ajuste_operacao",
            "operacao IN ('correcao', 'inclusao', 'exclusao')",
        )
        batch_op.drop_constraint(
            "ck_solicitacoes_ajuste_registro",
            type_="check",
        )
        batch_op.create_check_constraint(
            "ck_solicitacoes_ajuste_registro",
            "(operacao = 'inclusao' AND registro_ponto_id IS NULL) OR "
            "(operacao = 'correcao' AND registro_ponto_id IS NOT NULL) OR "
            "(operacao = 'exclusao')",
        )
        batch_op.drop_constraint(
            "fk_solicitacoes_registro_do_usuario",
            type_="foreignkey",
        )
        batch_op.create_foreign_key(
            "fk_solicitacoes_registro_do_usuario",
            "registros_ponto",
            ["registro_ponto_id", "usuario_id"],
            ["id", "usuario_id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    with op.batch_alter_table("solicitacoes_ajuste_ponto") as batch_op:
        batch_op.drop_constraint(
            "fk_solicitacoes_registro_do_usuario",
            type_="foreignkey",
        )
        batch_op.create_foreign_key(
            "fk_solicitacoes_registro_do_usuario",
            "registros_ponto",
            ["registro_ponto_id", "usuario_id"],
            ["id", "usuario_id"],
            ondelete="RESTRICT",
        )
        batch_op.drop_constraint(
            "ck_solicitacoes_ajuste_registro",
            type_="check",
        )
        batch_op.create_check_constraint(
            "ck_solicitacoes_ajuste_registro",
            "(operacao = 'inclusao' AND registro_ponto_id IS NULL) OR "
            "(operacao = 'correcao' AND registro_ponto_id IS NOT NULL)",
        )
        batch_op.drop_constraint(
            "ck_solicitacoes_ajuste_operacao",
            type_="check",
        )
        batch_op.create_check_constraint(
            "ck_solicitacoes_ajuste_operacao",
            "operacao IN ('correcao', 'inclusao')",
        )
