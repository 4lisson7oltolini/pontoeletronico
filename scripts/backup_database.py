"""Create, validate, encrypt, and retain a PostgreSQL backup."""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import make_url


def database_arguments(database_url: str) -> tuple[list[str], dict[str, str]]:
    url = make_url(database_url)
    if not url.drivername.startswith("postgresql"):
        raise RuntimeError("DATABASE_URL deve apontar para PostgreSQL.")
    if not url.host or not url.database:
        raise RuntimeError("DATABASE_URL deve conter host e nome do banco.")

    arguments = [
        "--host",
        url.host,
        "--dbname",
        url.database,
        "--no-password",
        "--format=custom",
    ]
    if url.port:
        arguments.extend(["--port", str(url.port)])
    if url.username:
        arguments.extend(["--username", url.username])

    environment = os.environ.copy()
    if url.password:
        environment["PGPASSWORD"] = url.password
    return arguments, environment


def run_command(
    arguments: list[str],
    environment: dict[str, str],
    *,
    input_text: str | None = None,
) -> None:
    completed = subprocess.run(
        arguments,
        env=environment,
        input=input_text,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        message = completed.stderr.strip()
        raise RuntimeError(
            f"Comando falhou com código {completed.returncode}"
            + (f": {message}" if message else "")
        )


def apply_retention(output_dir: Path, retention_days: int) -> list[Path]:
    cutoff = datetime.now() - timedelta(days=retention_days)
    removed: list[Path] = []
    for backup in output_dir.glob("ponto-facil-*.dump.gpg"):
        if datetime.fromtimestamp(backup.stat().st_mtime) < cutoff:
            backup.unlink()
            removed.append(backup)
    return removed


def main() -> int:
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="backups")
    parser.add_argument("--retention-days", type=int, default=30)
    arguments = parser.parse_args()

    if arguments.retention_days < 1:
        parser.error("--retention-days deve ser pelo menos 1.")

    database_url = os.getenv("DATABASE_URL")
    encryption_key = os.getenv("BACKUP_ENCRYPTION_KEY")
    if not database_url:
        print("ERRO: DATABASE_URL não configurada.", file=sys.stderr)
        return 2
    if not encryption_key:
        print(
            "ERRO: BACKUP_ENCRYPTION_KEY não configurada.",
            file=sys.stderr,
        )
        return 2
    for command in ("pg_dump", "pg_restore", "gpg"):
        if shutil.which(command) is None:
            print(f"ERRO: ferramenta obrigatória não encontrada: {command}", file=sys.stderr)
            return 2

    try:
        pg_arguments, environment = database_arguments(database_url)
        output_dir = Path(arguments.output_dir).resolve()
        output_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        dump_path = Path(
            tempfile.mkstemp(prefix="ponto-facil-", suffix=".dump")[1]
        )
        encrypted_path = output_dir / f"ponto-facil-{timestamp}.dump.gpg"

        run_command(
            ["pg_dump", *pg_arguments, "--file", str(dump_path)],
            environment,
        )
        run_command(
            ["pg_restore", "--list", str(dump_path)],
            environment,
        )

        gpg_environment = os.environ.copy()
        gpg_environment["BACKUP_ENCRYPTION_KEY"] = encryption_key
        run_command(
            [
                "gpg",
                "--batch",
                "--yes",
                "--pinentry-mode",
                "loopback",
                "--passphrase-fd",
                "0",
                "--symmetric",
                "--cipher-algo",
                "AES256",
                "--output",
                str(encrypted_path),
                str(dump_path),
            ],
            gpg_environment,
            input_text=encryption_key,
        )
        removed = apply_retention(output_dir, arguments.retention_days)
    except Exception as exc:
        print(f"ERRO: backup não concluído: {exc}", file=sys.stderr)
        return 1
    finally:
        if "dump_path" in locals():
            dump_path.unlink(missing_ok=True)

    print(
        f"Backup concluído: {encrypted_path.name}; "
        f"{len(locals().get('removed', []))} arquivo(s) antigo(s) removido(s)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
