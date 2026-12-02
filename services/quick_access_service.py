"""PIN authentication limited to quick employee time punches."""

import re
from datetime import datetime, timedelta

import bcrypt
from sqlalchemy import select
from sqlalchemy.orm import Session

from database.models import Usuario
from services.audit_service import record_audit_event
from utils.datetime_utils import now_local

PIN_PATTERN = re.compile(r"^[0-9]{4}$")
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_DURATION = timedelta(minutes=15)
QUICK_ACCESS_ERROR = "Número ou PIN inválidos, ou acesso temporariamente bloqueado."


class QuickAccessError(ValueError):
    """Raised when quick-punch PIN setup or authentication fails."""


def set_quick_access_pin(session: Session, user_id: int, pin: str) -> None:
    if not PIN_PATTERN.fullmatch(pin):
        raise QuickAccessError("O PIN deve ter exatamente 4 dígitos numéricos.")

    user = session.scalar(
        select(Usuario)
        .where(
            Usuario.id == user_id,
            Usuario.ativo.is_(True),
            Usuario.perfil == "funcionario",
        )
        .with_for_update()
    )
    if user is None:
        raise QuickAccessError("O acesso rápido está disponível apenas para funcionários ativos.")

    user.pin_ponto_hash = bcrypt.hashpw(
        pin.encode("ascii"), bcrypt.gensalt()
    ).decode("ascii")
    user.pin_ponto_falhas = 0
    user.pin_ponto_bloqueado_ate = None
    record_audit_event(
        session,
        "quick_access.pin_set",
        actor_id=user.id,
        target_id=user.id,
        entity="usuario",
        entity_id=user.id,
    )
    session.commit()


def remove_quick_access_pin(session: Session, user_id: int) -> None:
    user = session.scalar(
        select(Usuario)
        .where(
            Usuario.id == user_id,
            Usuario.ativo.is_(True),
            Usuario.perfil == "funcionario",
        )
        .with_for_update()
    )
    if user is None:
        raise QuickAccessError("O acesso rápido está disponível apenas para funcionários ativos.")

    user.pin_ponto_hash = None
    user.pin_ponto_falhas = 0
    user.pin_ponto_bloqueado_ate = None
    record_audit_event(
        session,
        "quick_access.pin_removed",
        actor_id=user.id,
        target_id=user.id,
        entity="usuario",
        entity_id=user.id,
    )
    session.commit()


def get_quick_access_user(session: Session, user_id: int) -> Usuario:
    user = session.scalar(
        select(Usuario).where(
            Usuario.id == user_id,
            Usuario.ativo.is_(True),
            Usuario.perfil == "funcionario",
            Usuario.pin_ponto_hash.is_not(None),
        )
    )
    if user is None:
        raise QuickAccessError(QUICK_ACCESS_ERROR)
    return user


def _lock_expiration_is_active(
    lock_expires_at: datetime | None, now: datetime
) -> bool:
    if lock_expires_at is None:
        return False
    if lock_expires_at.tzinfo is None and now.tzinfo is not None:
        lock_expires_at = lock_expires_at.replace(tzinfo=now.tzinfo)
    elif lock_expires_at.tzinfo is not None and now.tzinfo is None:
        now = now.replace(tzinfo=lock_expires_at.tzinfo)
    return lock_expires_at > now


def authenticate_quick_access(
    session: Session, employee_number: str, pin: str
) -> Usuario:
    try:
        user_id = int(employee_number.strip())
    except (AttributeError, ValueError):
        user_id = 0

    if user_id < 1:
        record_audit_event(session, "quick_access.login_failed")
        session.commit()
        raise QuickAccessError(QUICK_ACCESS_ERROR)

    user = session.scalar(
        select(Usuario).where(Usuario.id == user_id).with_for_update()
    )
    if user is None:
        record_audit_event(session, "quick_access.login_failed")
        session.commit()
        raise QuickAccessError(QUICK_ACCESS_ERROR)

    now = now_local()
    valid_pin = bool(PIN_PATTERN.fullmatch(pin)) if isinstance(pin, str) else False
    is_locked = _lock_expiration_is_active(user.pin_ponto_bloqueado_ate, now)
    credentials_valid = (
        user.ativo
        and user.perfil == "funcionario"
        and user.pin_ponto_hash is not None
        and valid_pin
        and not is_locked
        and bcrypt.checkpw(pin.encode("ascii"), user.pin_ponto_hash.encode("ascii"))
    )
    if not credentials_valid:
        if is_locked:
            user.pin_ponto_falhas = MAX_FAILED_ATTEMPTS
        else:
            if user.pin_ponto_bloqueado_ate is not None:
                user.pin_ponto_falhas = 0
                user.pin_ponto_bloqueado_ate = None
            user.pin_ponto_falhas += 1
            if user.pin_ponto_falhas >= MAX_FAILED_ATTEMPTS:
                user.pin_ponto_bloqueado_ate = now + LOCKOUT_DURATION
        record_audit_event(
            session,
            "quick_access.login_failed",
            target_id=user.id,
            entity="usuario",
            entity_id=user.id,
        )
        session.commit()
        raise QuickAccessError(QUICK_ACCESS_ERROR)

    user.pin_ponto_falhas = 0
    user.pin_ponto_bloqueado_ate = None
    record_audit_event(
        session,
        "quick_access.login_succeeded",
        actor_id=user.id,
        target_id=user.id,
        entity="usuario",
        entity_id=user.id,
    )
    session.commit()
    session.refresh(user)
    return user
