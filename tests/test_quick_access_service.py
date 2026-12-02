from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select

from database.models import EventoAuditoria
from services.auth_service import register_user
from services.quick_access_service import (
    LOCKOUT_DURATION,
    MAX_FAILED_ATTEMPTS,
    QuickAccessError,
    authenticate_quick_access,
    remove_quick_access_pin,
    set_quick_access_pin,
)


def test_quick_access_pin_is_hashed_and_only_audited_as_an_event(session):
    user = register_user(session, "Ana Silva", "ana@example.com", "senha-segura-123")

    set_quick_access_pin(session, user.id, "0042")

    assert user.pin_ponto_hash != "0042"
    assert authenticate_quick_access(session, str(user.id), "0042").id == user.id
    with pytest.raises(QuickAccessError):
        authenticate_quick_access(session, str(user.id), "9999")
    events = list(
        session.scalars(
            select(EventoAuditoria).where(
                EventoAuditoria.acao.like("quick_access.%")
            )
        )
    )
    assert {event.acao for event in events} == {
        "quick_access.pin_set",
        "quick_access.login_succeeded",
        "quick_access.login_failed",
    }
    assert all("0042" not in str(event.detalhes) for event in events)
    failed_event = next(
        event for event in events if event.acao == "quick_access.login_failed"
    )
    assert failed_event.detalhes == {}


def test_quick_access_rejects_non_four_digit_pins(session):
    user = register_user(session, "Ana Silva", "ana@example.com", "senha-segura-123")

    for pin in ("123", "12345", "12a4"):
        with pytest.raises(QuickAccessError, match="4 dígitos"):
            set_quick_access_pin(session, user.id, pin)


def test_only_active_employees_can_set_quick_access_pin(session):
    user = register_user(session, "Ana Silva", "ana@example.com", "senha-segura-123")
    user.perfil = "rh"
    session.commit()

    with pytest.raises(QuickAccessError, match="funcionários ativos"):
        set_quick_access_pin(session, user.id, "0042")


def test_quick_access_locks_after_failed_attempts_and_unlocks(session, monkeypatch):
    user = register_user(session, "Ana Silva", "ana@example.com", "senha-segura-123")
    set_quick_access_pin(session, user.id, "0042")
    now = datetime(2026, 12, 2, 9, 0, tzinfo=ZoneInfo("America/Sao_Paulo"))
    monkeypatch.setattr("services.quick_access_service.now_local", lambda: now)

    for _ in range(MAX_FAILED_ATTEMPTS):
        with pytest.raises(QuickAccessError):
            authenticate_quick_access(session, str(user.id), "9999")

    assert user.pin_ponto_falhas == MAX_FAILED_ATTEMPTS
    assert user.pin_ponto_bloqueado_ate == now + LOCKOUT_DURATION
    with pytest.raises(QuickAccessError):
        authenticate_quick_access(session, str(user.id), "0042")

    monkeypatch.setattr(
        "services.quick_access_service.now_local",
        lambda: now + LOCKOUT_DURATION,
    )
    with pytest.raises(QuickAccessError):
        authenticate_quick_access(session, str(user.id), "9999")
    assert user.pin_ponto_falhas == 1
    assert user.pin_ponto_bloqueado_ate is None

    assert authenticate_quick_access(session, str(user.id), "0042").id == user.id
    assert user.pin_ponto_falhas == 0
    assert user.pin_ponto_bloqueado_ate is None


def test_quick_access_pin_can_be_removed(session):
    user = register_user(session, "Ana Silva", "ana@example.com", "senha-segura-123")
    set_quick_access_pin(session, user.id, "0042")

    remove_quick_access_pin(session, user.id)

    assert user.pin_ponto_hash is None
    with pytest.raises(QuickAccessError, match="inválidos"):
        authenticate_quick_access(session, str(user.id), "0042")
