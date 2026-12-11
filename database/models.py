"""SQLAlchemy models for individual time tracking accounts."""

from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Declarative base for all application tables."""


class Usuario(Base):
    __tablename__ = "usuarios"
    __table_args__ = (
        CheckConstraint(
            "perfil IN ('admin', 'rh', 'funcionario')",
            name="ck_usuarios_perfil",
        ),
        Index("ix_usuarios_email", "email", unique=True),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    senha_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    pin_ponto_hash: Mapped[str | None] = mapped_column(String(255))
    pin_ponto_falhas: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    pin_ponto_bloqueado_ate: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    perfil: Mapped[str] = mapped_column(
        String(16), nullable=False, default="funcionario", server_default="funcionario"
    )
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    tema_preferencia: Mapped[str] = mapped_column(
        String(12), nullable=False, default="sistema"
    )
    alto_contraste: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    escala_texto: Mapped[Decimal] = mapped_column(
        Numeric(3, 2), nullable=False, default=Decimal("1.00")
    )
    reduzir_animacoes: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )

    registros_ponto: Mapped[list["RegistroPonto"]] = relationship(
        back_populates="usuario", cascade="all, delete-orphan"
    )
    folgas: Mapped[list["Folga"]] = relationship(
        back_populates="usuario", cascade="all, delete-orphan"
    )
    ajustes_ponto: Mapped[list["AjustePonto"]] = relationship(
        back_populates="usuario", cascade="all, delete-orphan"
    )
    configuracao_jornada: Mapped["ConfiguracaoJornada | None"] = relationship(
        back_populates="usuario", cascade="all, delete-orphan", uselist=False
    )
    feriados: Mapped[list["Feriado"]] = relationship(
        back_populates="usuario", cascade="all, delete-orphan"
    )


class AreaTrabalho(Base):
    __tablename__ = "areas_trabalho"
    __table_args__ = (
        CheckConstraint(
            "latitude BETWEEN -90 AND 90",
            name="ck_areas_trabalho_latitude",
        ),
        CheckConstraint(
            "longitude BETWEEN -180 AND 180",
            name="ck_areas_trabalho_longitude",
        ),
        CheckConstraint(
            "raio_metros > 0",
            name="ck_areas_trabalho_raio",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120), nullable=False)
    latitude: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    longitude: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    raio_metros: Mapped[int] = mapped_column(Integer, nullable=False, default=300)
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class RegistroPonto(Base):
    __tablename__ = "registros_ponto"
    __table_args__ = (
        CheckConstraint(
            "tipo_registro IN ('entrada', 'saida_intervalo', "
            "'retorno_intervalo', 'saida')",
            name="ck_registros_ponto_tipo",
        ),
        UniqueConstraint("id", "usuario_id", name="uq_registros_ponto_id_usuario"),
        UniqueConstraint(
            "usuario_id",
            "data_hora",
            name="uq_registros_ponto_usuario_horario",
        ),
        Index("ix_registros_ponto_usuario_data", "usuario_id", "data_hora"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False
    )
    tipo_registro: Mapped[str] = mapped_column(String(24), nullable=False)
    data_hora: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    origem: Mapped[str] = mapped_column(String(40), nullable=False, default="web")
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    usuario: Mapped[Usuario] = relationship(back_populates="registros_ponto")


class EvidenciaLocalizacao(Base):
    __tablename__ = "evidencias_localizacao"
    __table_args__ = (
        Index(
            "ix_evidencias_localizacao_ponto",
            "registro_ponto_id",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    registro_ponto_id: Mapped[int] = mapped_column(
        ForeignKey("registros_ponto.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"),
        nullable=False,
    )
    area_id: Mapped[int | None] = mapped_column(
        ForeignKey("areas_trabalho.id", ondelete="SET NULL")
    )
    latitude: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    longitude: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    precisao_metros: Mapped[Decimal] = mapped_column(
        Numeric(8, 2),
        nullable=False,
    )
    distancia_metros: Mapped[Decimal] = mapped_column(
        Numeric(8, 2),
        nullable=False,
    )
    coletada_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    validada_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )


class Folga(Base):
    __tablename__ = "folgas"
    __table_args__ = (
        CheckConstraint(
            "status IN ('planejada', 'realizada', 'cancelada')",
            name="ck_folgas_status",
        ),
        UniqueConstraint("usuario_id", "data", name="uq_folgas_usuario_data"),
        Index("ix_folgas_usuario_data", "usuario_id", "data"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False
    )
    data: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="planejada")
    observacao: Mapped[str | None] = mapped_column(String(500))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    usuario: Mapped[Usuario] = relationship(back_populates="folgas")


class AjustePonto(Base):
    __tablename__ = "ajustes_ponto"
    __table_args__ = (
        ForeignKeyConstraint(
            ["registro_ponto_id", "usuario_id"],
            ["registros_ponto.id", "registros_ponto.usuario_id"],
            ondelete="RESTRICT",
            name="fk_ajustes_registro_do_usuario",
        ),
        CheckConstraint(
            "operacao IN ('correcao', 'inclusao')", name="ck_ajustes_ponto_operacao"
        ),
        Index("ix_ajustes_ponto_usuario_data", "usuario_id", "criado_em"),
        Index(
            "ix_ajustes_usuario_registro_data",
            "usuario_id",
            "registro_ponto_id",
            "criado_em",
            "id",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False
    )
    registro_ponto_id: Mapped[int] = mapped_column(nullable=False)
    horario_original: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    horario_corrigido: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    justificativa: Mapped[str] = mapped_column(String(1000), nullable=False)
    operacao: Mapped[str] = mapped_column(String(12), nullable=False, default="correcao")
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    usuario: Mapped[Usuario] = relationship(back_populates="ajustes_ponto")


class SolicitacaoAjustePonto(Base):
    __tablename__ = "solicitacoes_ajuste_ponto"
    __table_args__ = (
        CheckConstraint(
            "operacao IN ('correcao', 'inclusao', 'exclusao')",
            name="ck_solicitacoes_ajuste_operacao",
        ),
        CheckConstraint(
            "status IN ('pendente', 'aprovada', 'rejeitada')",
            name="ck_solicitacoes_ajuste_status",
        ),
        CheckConstraint(
            "(operacao = 'inclusao' AND registro_ponto_id IS NULL) OR "
            "(operacao = 'correcao' AND registro_ponto_id IS NOT NULL) OR "
            "(operacao = 'exclusao')",
            name="ck_solicitacoes_ajuste_registro",
        ),
        CheckConstraint(
            "tipo_registro IN ('entrada', 'saida_intervalo', "
            "'retorno_intervalo', 'saida')",
            name="ck_solicitacoes_ajuste_tipo",
        ),
        CheckConstraint(
            "(status = 'pendente' AND decidido_por_id IS NULL AND decidido_em IS NULL) "
            "OR (status IN ('aprovada', 'rejeitada') AND decidido_por_id IS NOT NULL "
            "AND decidido_em IS NOT NULL)",
            name="ck_solicitacoes_ajuste_decisao",
        ),
        ForeignKeyConstraint(
            ["registro_ponto_id", "usuario_id"],
            ["registros_ponto.id", "registros_ponto.usuario_id"],
            ondelete="SET NULL",
            name="fk_solicitacoes_registro_do_usuario",
        ),
        Index("ix_solicitacoes_status_data", "status", "criado_em"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False
    )
    registro_ponto_id: Mapped[int | None] = mapped_column(Integer)
    operacao: Mapped[str] = mapped_column(String(12), nullable=False)
    tipo_registro: Mapped[str] = mapped_column(String(24), nullable=False)
    horario_solicitado: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    justificativa: Mapped[str] = mapped_column(String(1000), nullable=False)
    status: Mapped[str] = mapped_column(
        String(12), nullable=False, default="pendente", server_default="pendente"
    )
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    decidido_por_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="RESTRICT")
    )
    decidido_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    observacao_decisao: Mapped[str | None] = mapped_column(String(1000))
    solicitante: Mapped[Usuario] = relationship(foreign_keys=[usuario_id])
    decisor: Mapped[Usuario | None] = relationship(foreign_keys=[decidido_por_id])


class ConfiguracaoJornada(Base):
    __tablename__ = "configuracoes_jornada"
    __table_args__ = (
        CheckConstraint("horas_diarias_referencia > 0", name="ck_jornada_horas_diarias"),
        CheckConstraint("horas_semanais_referencia > 0", name="ck_jornada_horas_semanais"),
        CheckConstraint("quantidade_intervalos >= 0", name="ck_jornada_intervalos"),
        UniqueConstraint("usuario_id", name="uq_configuracoes_jornada_usuario"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False
    )
    horas_diarias_referencia: Mapped[Decimal] = mapped_column(
        Numeric(4, 2), nullable=False, default=Decimal("8.00")
    )
    horas_semanais_referencia: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("48.00")
    )
    horario_entrada_preferencial: Mapped[time | None] = mapped_column(Time)
    horario_saida_preferencial: Mapped[time | None] = mapped_column(Time)
    quantidade_intervalos: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    fuso_horario: Mapped[str] = mapped_column(
        String(64), nullable=False, default="America/Sao_Paulo"
    )

    usuario: Mapped[Usuario] = relationship(back_populates="configuracao_jornada")


class Feriado(Base):
    __tablename__ = "feriados"
    __table_args__ = (
        UniqueConstraint("usuario_id", "data", name="uq_feriados_usuario_data"),
        Index("ix_feriados_usuario_data", "usuario_id", "data"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False
    )
    data: Mapped[date] = mapped_column(Date, nullable=False)
    descricao: Mapped[str] = mapped_column(String(200), nullable=False)
    tipo: Mapped[str] = mapped_column(String(40), nullable=False)

    usuario: Mapped[Usuario] = relationship(back_populates="feriados")


class Notificacao(Base):
    __tablename__ = "notificacoes"
    __table_args__ = (
        Index(
            "ix_notificacoes_usuario_lida_criada",
            "usuario_id",
            "lida_em",
            "criada_em",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False
    )
    solicitacao_id: Mapped[int | None] = mapped_column(
        ForeignKey("solicitacoes_ajuste_ponto.id", ondelete="SET NULL")
    )
    tipo: Mapped[str] = mapped_column(String(32), nullable=False)
    titulo: Mapped[str] = mapped_column(String(120), nullable=False)
    mensagem: Mapped[str] = mapped_column(String(500), nullable=False)
    criada_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    lida_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class EventoAuditoria(Base):
    __tablename__ = "eventos_auditoria"
    __table_args__ = (
        Index("ix_eventos_auditoria_criado_id", "criado_em", "id"),
        Index(
            "ix_eventos_auditoria_alvo_criado",
            "alvo_usuario_id",
            "criado_em",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    ator_usuario_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="SET NULL")
    )
    alvo_usuario_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="SET NULL")
    )
    acao: Mapped[str] = mapped_column(String(64), nullable=False)
    entidade: Mapped[str | None] = mapped_column(String(40))
    entidade_id: Mapped[int | None] = mapped_column(Integer)
    detalhes: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class TokenRedefinicaoSenha(Base):
    __tablename__ = "tokens_redefinicao_senha"
    __table_args__ = (
        Index("ix_tokens_redefinicao_usuario_expira", "usuario_id", "expira_em"),
        Index("ix_tokens_redefinicao_hash", "token_hash", unique=True),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    canal: Mapped[str] = mapped_column(String(12), nullable=False)
    criado_por_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="SET NULL")
    )
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expira_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    usado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class EnvioRelatorioMensal(Base):
    __tablename__ = "envios_relatorios_mensais"
    __table_args__ = (
        UniqueConstraint(
            "usuario_id",
            "ano",
            "mes",
            name="uq_envios_relatorios_usuario_periodo",
        ),
        CheckConstraint("mes BETWEEN 1 AND 12", name="ck_envios_relatorios_mes"),
        CheckConstraint(
            "status IN ('pendente', 'enviado')",
            name="ck_envios_relatorios_status",
        ),
        Index(
            "ix_envios_relatorios_status_periodo",
            "status",
            "ano",
            "mes",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False
    )
    ano: Mapped[int] = mapped_column(Integer, nullable=False)
    mes: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(12), nullable=False, default="pendente", server_default="pendente"
    )
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    enviado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
