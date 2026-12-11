"""Account-scoped time punch operations."""

from datetime import date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database.models import AjustePonto, RegistroPonto, Usuario
from services.audit_service import record_audit_event
from services.location_service import (
    LocationError,
    record_location_evidence,
    validate_punch_location,
)
from utils.datetime_utils import app_timezone, now_local

PUNCH_SEQUENCE = ("entrada", "saida_intervalo", "retorno_intervalo", "saida")


class PontoError(ValueError):
    """Raised when a time punch or correction violates business rules."""


def _to_local(timestamp: datetime) -> datetime:
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        return timestamp.replace(tzinfo=app_timezone())
    return timestamp.astimezone(app_timezone())


def _validate_retroactive_date(day: date) -> None:
    today = now_local().date()
    if day >= today:
        raise PontoError("Só é possível alterar dias anteriores a hoje.")
    if (day.year, day.month) != (today.year, today.month):
        raise PontoError("Alterações retroativas estão disponíveis somente no mês atual.")


def _validate_correction_date(day: date) -> None:
    today = now_local().date()
    if day > today:
        raise PontoError("Não é possível corrigir uma marcação futura.")
    if (day.year, day.month) != (today.year, today.month):
        raise PontoError("Correções estão disponíveis somente para o mês atual.")


def _latest_adjustments(
    session: Session, user_id: int, punches: list[RegistroPonto]
) -> dict[int, AjustePonto]:
    if not punches:
        return {}
    adjustments = session.scalars(
        select(AjustePonto)
        .where(
            AjustePonto.usuario_id == user_id,
            AjustePonto.registro_ponto_id.in_([punch.id for punch in punches]),
        )
        .order_by(AjustePonto.criado_em, AjustePonto.id)
    )
    latest: dict[int, AjustePonto] = {}
    for adjustment in adjustments:
        latest[adjustment.registro_ponto_id] = adjustment
    return latest


def effective_punch_times(
    session: Session, user_id: int, punches: list[RegistroPonto]
) -> dict[int, datetime]:
    latest = _latest_adjustments(session, user_id, punches)
    return {
        punch.id: _to_local(
            latest[punch.id].horario_corrigido
            if punch.id in latest
            else punch.data_hora
        )
        for punch in punches
    }


def latest_punch(
    session: Session, user_id: int
) -> tuple[RegistroPonto | None, datetime | None]:
    latest_adjustment_time = (
        select(AjustePonto.horario_corrigido)
        .where(
            AjustePonto.usuario_id == user_id,
            AjustePonto.registro_ponto_id == RegistroPonto.id,
        )
        .order_by(AjustePonto.criado_em.desc(), AjustePonto.id.desc())
        .limit(1)
        .correlate(RegistroPonto)
        .scalar_subquery()
    )
    effective_time = func.coalesce(
        latest_adjustment_time, RegistroPonto.data_hora
    )
    statement = (
        select(RegistroPonto, effective_time)
        .where(RegistroPonto.usuario_id == user_id)
        .order_by(effective_time.desc(), RegistroPonto.id.desc())
        .limit(1)
    )
    result = session.execute(statement).first()
    if result is None:
        return None, None
    punch, adjusted_time = result
    return punch, _to_local(adjusted_time or punch.data_hora)


def _validate_day_sequence(
    punches: list[RegistroPonto],
    effective_times: dict[int, datetime],
    *,
    candidate_type: str | None = None,
    candidate_time: datetime | None = None,
    excluded_id: int | None = None,
) -> None:
    entries = [
        (effective_times[punch.id], punch.tipo_registro)
        for punch in punches
        if punch.id != excluded_id
    ]
    if candidate_type is not None and candidate_time is not None:
        entries.append((candidate_time, candidate_type))
    entries.sort(key=lambda item: item[0])

    types = [kind for _, kind in entries]
    if len({timestamp for timestamp, _ in entries}) != len(entries):
        raise PontoError("Já existe uma marcação neste mesmo horário.")
    if len(set(types)) != len(types):
        raise PontoError("Já existe uma marcação desse tipo neste dia.")
    positions = [PUNCH_SEQUENCE.index(kind) for kind in types]
    if positions and (
        positions[0] != 0
        or any(current <= previous for previous, current in zip(positions, positions[1:]))
    ):
        raise PontoError(
            "As marcações do dia precisam manter a sequência: entrada, "
            "saída para intervalo, retorno e saída final."
        )


def _punches_for_day(
    session: Session, user_id: int, day: date
) -> list[RegistroPonto]:
    month_start = day.replace(day=1)
    if day.month == 12:
        next_month = date(day.year + 1, 1, 1)
    else:
        next_month = date(day.year, day.month + 1, 1)
    month_start_at = datetime.combine(month_start, time.min, tzinfo=app_timezone())
    next_month_at = datetime.combine(next_month, time.min, tzinfo=app_timezone())
    punches = list(
        session.scalars(
            select(RegistroPonto)
            .where(
                RegistroPonto.usuario_id == user_id,
                RegistroPonto.data_hora >= month_start_at,
                RegistroPonto.data_hora < next_month_at,
            )
            .order_by(RegistroPonto.data_hora, RegistroPonto.id)
        )
    )
    effective_times = effective_punch_times(session, user_id, punches)
    return [punch for punch in punches if effective_times[punch.id].date() == day]


def _expected_punch_type(
    existing_punches: list[RegistroPonto],
    effective_times: dict[int, datetime],
    timestamp: datetime,
) -> str:
    ordered_punches = sorted(
        existing_punches,
        key=lambda punch: (effective_times[punch.id], punch.id),
    )
    open_shift: list[RegistroPonto] = []
    for existing in ordered_punches:
        if existing.tipo_registro == PUNCH_SEQUENCE[0]:
            open_shift = [existing]
        elif open_shift:
            open_shift.append(existing)
            if existing.tipo_registro == PUNCH_SEQUENCE[-1]:
                open_shift = []

    active_start = effective_times[open_shift[0].id] if open_shift else None
    active_shift_is_current = bool(
        active_start
        and timedelta(0) <= timestamp - active_start <= timedelta(hours=24)
    )
    has_entry_today = any(
        existing.tipo_registro == PUNCH_SEQUENCE[0]
        and effective_times[existing.id].date() == timestamp.date()
        for existing in existing_punches
    )
    expected_type = "" if has_entry_today else PUNCH_SEQUENCE[0]
    if active_shift_is_current and open_shift:
        last_kind = open_shift[-1].tipo_registro
        expected_type = (
            PUNCH_SEQUENCE[PUNCH_SEQUENCE.index(last_kind) + 1]
            if last_kind != PUNCH_SEQUENCE[-1]
            else ""
        )
    return expected_type


def get_next_punch_type(session: Session, user_id: int) -> str | None:
    account = session.scalar(
        select(Usuario).where(
            Usuario.id == user_id,
            Usuario.ativo.is_(True),
            Usuario.perfil == "funcionario",
        )
    )
    if account is None:
        raise PontoError("Conta não encontrada ou inativa.")

    existing_punches = list(
        session.scalars(
            select(RegistroPonto)
            .where(RegistroPonto.usuario_id == user_id)
            .order_by(RegistroPonto.data_hora, RegistroPonto.id)
        )
    )
    effective_times = effective_punch_times(session, user_id, existing_punches)
    return _expected_punch_type(existing_punches, effective_times, now_local()) or None


def register_punch(
    session: Session,
    user_id: int,
    tipo_registro: str,
    origem: str = "web",
    location: dict | None = None,
) -> RegistroPonto:
    if tipo_registro not in PUNCH_SEQUENCE:
        raise PontoError("Tipo de marcação inválido.")
    if origem not in {"web", "mobile", "acesso_rapido"}:
        raise PontoError("Origem de marcação inválida.")

    account = session.scalar(select(Usuario).where(Usuario.id == user_id).with_for_update())
    if account is None or not account.ativo:
        raise PontoError("Conta não encontrada ou inativa.")
    if origem == "acesso_rapido" and (
        account.perfil != "funcionario" or account.pin_ponto_hash is None
    ):
        raise PontoError("Acesso rápido disponível apenas para funcionários.")

    timestamp = now_local()
    try:
        area, latitude, longitude, accuracy = validate_punch_location(
            session,
            user_id,
            location,
        )
    except LocationError as exc:
        record_audit_event(
            session,
            "punch.location_denied",
            actor_id=user_id,
            target_id=user_id,
            entity="registro_ponto",
            details={"origin": origem, "reason": str(exc)},
        )
        session.commit()
        raise PontoError(str(exc)) from exc

    existing_punches = list(
        session.scalars(
            select(RegistroPonto)
            .where(RegistroPonto.usuario_id == user_id)
            .order_by(RegistroPonto.data_hora, RegistroPonto.id)
        )
    )
    effective_times = effective_punch_times(session, user_id, existing_punches)
    expected_type = _expected_punch_type(existing_punches, effective_times, timestamp)
    if expected_type != tipo_registro:
        raise PontoError(
            f"Marcação fora de sequência. Próxima marcação esperada: "
            f"{expected_type or 'nenhuma (jornada já encerrada hoje)'}."
        )

    punch = RegistroPonto(
        usuario_id=user_id,
        tipo_registro=tipo_registro,
        data_hora=timestamp,
        origem=origem,
        criado_em=timestamp,
    )
    session.add(punch)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise PontoError("Já existe uma marcação neste mesmo horário.") from exc
    record_location_evidence(
        session,
        punch.id,
        user_id,
        location,
        area,
        latitude,
        longitude,
        accuracy,
    )
    record_audit_event(
        session,
        "punch.registered",
        actor_id=user_id,
        target_id=user_id,
        entity="registro_ponto",
        entity_id=punch.id,
        details={
            "punch_type": tipo_registro,
            "timestamp": timestamp.isoformat(),
            "origin": origem,
        },
    )
    session.commit()
    session.refresh(punch)
    return punch


def list_punches(
    session: Session, user_id: int, start: datetime | None = None, end: datetime | None = None
) -> list[RegistroPonto]:
    statement = select(RegistroPonto).where(RegistroPonto.usuario_id == user_id)
    if start is not None:
        statement = statement.where(RegistroPonto.data_hora >= start)
    if end is not None:
        statement = statement.where(RegistroPonto.data_hora < end)
    return list(
        session.scalars(
            statement.order_by(RegistroPonto.data_hora.desc(), RegistroPonto.id.desc())
        )
    )


def _stage_punch_correction(
    session: Session, user_id: int, punch_id: int, corrected_at: datetime, justification: str
) -> AjustePonto:
    reason = justification.strip()
    if not reason or len(reason) > 1000:
        raise PontoError("A justificativa é obrigatória (até 1000 caracteres).")
    corrected_local = _to_local(corrected_at)

    account = session.scalar(
        select(Usuario).where(Usuario.id == user_id).with_for_update()
    )
    if account is None or not account.ativo:
        raise PontoError("Conta não encontrada ou inativa.")
    punch = session.scalar(
        select(RegistroPonto).where(
            RegistroPonto.id == punch_id, RegistroPonto.usuario_id == user_id
        )
    )
    if punch is None:
        raise PontoError("Registro não encontrado.")
    _validate_correction_date(corrected_local.date())
    current_time = effective_punch_times(session, user_id, [punch])[punch.id]
    _validate_correction_date(current_time.date())
    day_punches = _punches_for_day(session, user_id, corrected_local.date())
    day_times = effective_punch_times(session, user_id, day_punches)
    if current_time.date() != corrected_local.date():
        old_day_punches = _punches_for_day(session, user_id, current_time.date())
        old_day_times = effective_punch_times(session, user_id, old_day_punches)
        _validate_day_sequence(
            old_day_punches,
            old_day_times,
            excluded_id=punch.id,
        )
    _validate_day_sequence(
        day_punches,
        day_times,
        candidate_type=punch.tipo_registro,
        candidate_time=corrected_local,
        excluded_id=punch.id,
    )
    adjustment = AjustePonto(
        usuario_id=user_id,
        registro_ponto_id=punch.id,
        horario_original=current_time,
        horario_corrigido=corrected_local,
        justificativa=reason,
        operacao="correcao",
        criado_em=now_local(),
    )
    session.add(adjustment)
    return adjustment


def correct_punch(
    session: Session, user_id: int, punch_id: int, corrected_at: datetime, justification: str
) -> AjustePonto:
    adjustment = _stage_punch_correction(
        session, user_id, punch_id, corrected_at, justification
    )
    session.flush()
    record_audit_event(
        session,
        "punch.corrected",
        actor_id=user_id,
        target_id=user_id,
        entity="ajuste_ponto",
        entity_id=adjustment.id,
        details={"punch_id": punch_id},
    )
    session.commit()
    return adjustment


def _stage_retroactive_punch(
    session: Session,
    user_id: int,
    day: date,
    tipo_registro: str,
    punch_time: time,
    justification: str,
) -> RegistroPonto:
    reason = justification.strip()
    if not reason or len(reason) > 1000:
        raise PontoError("A justificativa é obrigatória (até 1000 caracteres).")
    if tipo_registro not in PUNCH_SEQUENCE:
        raise PontoError("Tipo de marcação inválido.")
    _validate_retroactive_date(day)

    account = session.scalar(
        select(Usuario).where(Usuario.id == user_id).with_for_update()
    )
    if account is None or not account.ativo:
        raise PontoError("Conta não encontrada ou inativa.")

    timestamp = datetime.combine(day, punch_time, tzinfo=app_timezone())
    day_punches = _punches_for_day(session, user_id, day)
    day_times = effective_punch_times(session, user_id, day_punches)
    _validate_day_sequence(
        day_punches,
        day_times,
        candidate_type=tipo_registro,
        candidate_time=timestamp,
    )

    punch = RegistroPonto(
        usuario_id=user_id,
        tipo_registro=tipo_registro,
        data_hora=timestamp,
        origem="ajuste_manual",
        criado_em=now_local(),
    )
    session.add(punch)
    session.flush()
    session.add(
        AjustePonto(
            usuario_id=user_id,
            registro_ponto_id=punch.id,
            horario_original=timestamp,
            horario_corrigido=timestamp,
            justificativa=reason,
            operacao="inclusao",
            criado_em=now_local(),
        )
    )
    return punch


def add_retroactive_punch(
    session: Session,
    user_id: int,
    day: date,
    tipo_registro: str,
    punch_time: time,
    justification: str,
) -> RegistroPonto:
    punch = _stage_retroactive_punch(
        session, user_id, day, tipo_registro, punch_time, justification
    )
    session.flush()
    record_audit_event(
        session,
        "punch.retroactive_added",
        actor_id=user_id,
        target_id=user_id,
        entity="registro_ponto",
        entity_id=punch.id,
        details={
            "punch_type": tipo_registro,
            "timestamp": punch.data_hora.isoformat(),
        },
    )
    session.commit()
    session.refresh(punch)
    return punch


def list_adjustments(session: Session, user_id: int) -> list[AjustePonto]:
    return list(
        session.scalars(
            select(AjustePonto)
            .where(AjustePonto.usuario_id == user_id)
            .order_by(AjustePonto.criado_em.desc(), AjustePonto.id.desc())
        )
    )
