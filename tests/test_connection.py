import pytest

from database.connection import get_database_url, get_engine, get_session_factory


def test_postgresql_urls_use_the_installed_psycopg_driver(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:password@localhost/ponto_facil")

    assert get_database_url() == "postgresql+psycopg://user:password@localhost/ponto_facil"


def test_sqlite_is_rejected_as_an_application_database(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite+pysqlite:///:memory:")

    with pytest.raises(RuntimeError, match="PostgreSQL"):
        get_database_url()


def test_application_engine_uses_small_neon_friendly_pool(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://user:password@ep-example-pooler.us-east-1.aws.neon.tech/ponto_facil",
    )
    get_engine.cache_clear()
    get_session_factory.cache_clear()

    engine = get_engine()
    pool = engine.pool

    assert pool._pre_ping is True
    assert pool.size() == 2
    assert pool._max_overflow == 1
    assert pool._timeout == 30
    assert pool._recycle == 1800
    engine.dispose()
