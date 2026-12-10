from datetime import datetime
from decimal import Decimal

import pytest

from database.models import AreaTrabalho
from services.auth_service import register_admin_user
from services.location_service import (
    LocationError,
    create_work_area,
    geocode_address,
    haversine_meters,
    validate_punch_location,
)
from utils.datetime_utils import app_timezone


def test_geocode_address_returns_coordinates(monkeypatch):
    payload = (
        '[{"lat":"-23.550520","lon":"-46.633308",'
        '"display_name":"Avenida Paulista, Sao Paulo"}]'
    ).encode("utf-8")

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return False

        def read(self):
            return payload

    monkeypatch.setattr(
        "services.location_service.urlopen",
        lambda request, timeout: FakeResponse(),
    )

    results = geocode_address("Avenida Paulista, Sao Paulo")

    assert results[0]["latitude"] == pytest.approx(-23.550520)
    assert results[0]["longitude"] == pytest.approx(-46.633308)


def test_haversine_calculates_zero_and_known_distance():
    assert haversine_meters(-23.5505, -46.6333, -23.5505, -46.6333) == pytest.approx(
        0,
        abs=0.01,
    )
    distance = haversine_meters(-23.5505, -46.6333, -23.5515, -46.6333)
    assert 100 < distance < 150


def test_location_inside_active_area_is_accepted(session, monkeypatch):
    admin = register_admin_user(
        session,
        "Admin",
        "admin-location@example.com",
        "senha-admin-segura-123",
    )
    area = create_work_area(
        session,
        admin.id,
        "Matriz",
        -23.5505,
        -46.6333,
        300,
        True,
    )
    now = datetime.now(app_timezone())
    monkeypatch.setattr(
        "services.location_service.now_local",
        lambda: now,
    )
    matched, latitude, longitude, accuracy = validate_punch_location(
        session,
        admin.id,
        {
            "latitude": -23.5505,
            "longitude": -46.6333,
            "accuracy": 20,
            "collected_at": now.timestamp(),
        },
    )

    assert matched.id == area.id
    assert latitude == Decimal("-23.550500")
    assert longitude == Decimal("-46.633300")
    assert accuracy == Decimal("20")


def test_location_outside_active_area_is_rejected(session, monkeypatch):
    session.add(
        AreaTrabalho(
            nome="Matriz",
            latitude=Decimal("-23.550500"),
            longitude=Decimal("-46.633300"),
            raio_metros=300,
            ativo=True,
            criado_em=datetime.now(app_timezone()),
        )
    )
    session.commit()
    now = datetime.now(app_timezone())
    monkeypatch.setattr(
        "services.location_service.now_local",
        lambda: now,
    )

    with pytest.raises(LocationError, match="fora das áreas"):
        validate_punch_location(
            session,
            1,
            {
                "latitude": -23.5605,
                "longitude": -46.6433,
                "accuracy": 20,
                "collected_at": now.timestamp(),
            },
        )


def test_location_accuracy_too_low_is_rejected(session, monkeypatch):
    session.add(
        AreaTrabalho(
            nome="Matriz",
            latitude=Decimal("-23.550500"),
            longitude=Decimal("-46.633300"),
            raio_metros=300,
            ativo=True,
            criado_em=datetime.now(app_timezone()),
        )
    )
    session.commit()
    now = datetime.now(app_timezone())
    monkeypatch.setattr(
        "services.location_service.now_local",
        lambda: now,
    )

    with pytest.raises(LocationError, match="imprecisa"):
        validate_punch_location(
            session,
            1,
            {
                "latitude": -23.5505,
                "longitude": -46.6333,
                "accuracy": 500,
                "collected_at": now.timestamp(),
            },
        )
