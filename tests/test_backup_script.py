import pytest

from scripts.backup_database import database_arguments


def test_backup_database_arguments_do_not_put_password_in_arguments(monkeypatch):
    arguments, environment = database_arguments(
        "postgresql+psycopg://backup_user:secret@ep-example-pooler.us-east-1.aws.neon.tech:5432/ponto_facil"
    )

    assert "--host" in arguments
    assert "ep-example-pooler.us-east-1.aws.neon.tech" in arguments
    assert "--port" in arguments
    assert "5432" in arguments
    assert "--dbname" in arguments
    assert "ponto_facil" in arguments
    assert "secret" not in arguments
    assert environment["PGPASSWORD"] == "secret"


def test_backup_database_arguments_reject_non_postgresql_url():
    with pytest.raises(RuntimeError, match="PostgreSQL"):
        database_arguments("sqlite+pysqlite:///:memory:")
