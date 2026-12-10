"""Add configurable work areas and punch location evidence.

Revision ID: 0010_work_locations
Revises: 0009_punch_uniqueness
"""
from alembic import op
import sqlalchemy as sa


revision = "0010_work_locations"
down_revision = "0009_punch_uniqueness"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "areas_trabalho",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nome", sa.String(length=120), nullable=False),
        sa.Column("latitude", sa.Numeric(9, 6), nullable=False),
        sa.Column("longitude", sa.Numeric(9, 6), nullable=False),
        sa.Column("raio_metros", sa.Integer(), nullable=False, server_default="300"),
        sa.Column("ativo", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "latitude BETWEEN -90 AND 90",
            name="ck_areas_trabalho_latitude",
        ),
        sa.CheckConstraint(
            "longitude BETWEEN -180 AND 180",
            name="ck_areas_trabalho_longitude",
        ),
        sa.CheckConstraint(
            "raio_metros > 0",
            name="ck_areas_trabalho_raio",
        ),
    )
    op.create_table(
        "evidencias_localizacao",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("registro_ponto_id", sa.Integer(), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("area_id", sa.Integer(), nullable=True),
        sa.Column("latitude", sa.Numeric(9, 6), nullable=False),
        sa.Column("longitude", sa.Numeric(9, 6), nullable=False),
        sa.Column("precisao_metros", sa.Numeric(8, 2), nullable=False),
        sa.Column("distancia_metros", sa.Numeric(8, 2), nullable=False),
        sa.Column("coletada_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("validada_em", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["registro_ponto_id"],
            ["registros_ponto.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["usuario_id"],
            ["usuarios.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["area_id"],
            ["areas_trabalho.id"],
            ondelete="SET NULL",
        ),
        sa.UniqueConstraint(
            "registro_ponto_id",
            name="uq_evidencias_localizacao_ponto",
        ),
    )
    op.create_index(
        "ix_evidencias_localizacao_ponto",
        "evidencias_localizacao",
        ["registro_ponto_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_evidencias_localizacao_ponto",
        table_name="evidencias_localizacao",
    )
    op.drop_table("evidencias_localizacao")
    op.drop_table("areas_trabalho")
