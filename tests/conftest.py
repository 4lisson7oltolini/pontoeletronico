import pytest
from decimal import Decimal
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database.models import Base


@pytest.fixture(autouse=True)
def isolate_location_validation_in_unit_tests(monkeypatch):
    """Keep legacy service tests independent from browser coordinates."""
    fake_area = type("FakeArea", (), {"id": 1})()
    monkeypatch.setattr(
        "services.ponto_service.validate_punch_location",
        lambda session, user_id, location: (
            fake_area,
            Decimal("0"),
            Decimal("0"),
            Decimal("10"),
        ),
    )
    monkeypatch.setattr(
        "services.ponto_service.record_location_evidence",
        lambda *args, **kwargs: None,
    )


@pytest.fixture
def session():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as test_session:
        yield test_session
    engine.dispose()
