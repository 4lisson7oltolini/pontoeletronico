"""SQLAlchemy engine and session configuration."""

from contextlib import contextmanager
from functools import lru_cache
import os
from typing import Iterator

from dotenv import load_dotenv
from sqlalchemy import Engine, create_engine, make_url
from sqlalchemy.orm import Session, sessionmaker
from streamlit.errors import StreamlitSecretNotFoundError

load_dotenv()


def _positive_int_setting(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        parsed = int(value)
    except ValueError:
        return default
    return parsed if parsed > 0 else default


def _nonnegative_int_setting(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        parsed = int(value)
    except ValueError:
        return default
    return parsed if parsed >= 0 else default


def get_database_url() -> str:
    """Read the database URL from the environment or Streamlit secrets."""
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        try:
            import streamlit as st

            database_url = st.secrets.get("DATABASE_URL")
        except (ImportError, FileNotFoundError, StreamlitSecretNotFoundError):
            database_url = None

    if not database_url:
        raise RuntimeError(
            "DATABASE_URL não configurada. Defina-a no arquivo .env "
            "ou nos Streamlit Secrets."
        )
    url = make_url(str(database_url))
    if not url.drivername.startswith("postgresql"):
        raise RuntimeError("DATABASE_URL deve apontar para uma instância PostgreSQL.")
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+psycopg")
    return url.render_as_string(hide_password=False)


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Create the application engine once per process."""
    return create_engine(
        get_database_url(),
        pool_pre_ping=True,
        pool_size=_positive_int_setting("DATABASE_POOL_SIZE", 2),
        max_overflow=_nonnegative_int_setting("DATABASE_MAX_OVERFLOW", 1),
        pool_timeout=_positive_int_setting("DATABASE_POOL_TIMEOUT", 30),
        pool_recycle=_positive_int_setting("DATABASE_POOL_RECYCLE", 1800),
        connect_args={"connect_timeout": _positive_int_setting("DATABASE_CONNECT_TIMEOUT", 10)},
    )


@lru_cache(maxsize=1)
def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


@lru_cache(maxsize=1)
def upgrade_database() -> str:
    """Apply pending Alembic migrations once per application process."""
    from alembic import command
    from alembic.config import Config

    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    config = Config(os.path.join(project_root, "alembic.ini"))
    config.set_main_option("sqlalchemy.url", get_database_url().replace("%", "%%"))
    command.upgrade(config, "head")
    return "Banco de dados atualizado."


@contextmanager
def session_scope() -> Iterator[Session]:
    """Provide a session and always close it after the request."""
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
