"""Conexión a PostgreSQL (Cyclothing) vía variables de entorno.

No hay credenciales hardcodeadas. Orden de prioridad:
  CYCLOTHING_DB_*  ->  PG*  ->  valores por defecto no secretos.

`.env` en la raíz se carga si existe (sin sobreescribir variables ya presentes).
"""
from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path

import psycopg2

ENV_FILE = ".env"


def load_env_file(path: str | os.PathLike = ENV_FILE) -> None:
    """Carga KEY=VALUE desde un archivo .env sin pisar variables ya definidas."""
    p = Path(path)
    if not p.exists():
        return
    for raw in p.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


def db_config() -> dict:
    """Construye kwargs para psycopg2.connect desde el entorno. No devuelve secretos a logs."""
    load_env_file()
    env = os.environ
    return {
        "host": env.get("CYCLOTHING_DB_HOST") or env.get("PGHOST") or "localhost",
        "port": int(env.get("CYCLOTHING_DB_PORT") or env.get("PGPORT") or "5432"),
        "database": env.get("CYCLOTHING_DB_NAME") or env.get("PGDATABASE") or "cyclothing",
        "user": env.get("CYCLOTHING_DB_USER") or env.get("PGUSER") or "cyclothing_dev",
        "password": env.get("CYCLOTHING_DB_PASSWORD") or env.get("PGPASSWORD") or "",
    }


def connect(*, readonly: bool = False, autocommit: bool = False) -> psycopg2.extensions.connection:
    con = psycopg2.connect(**db_config())
    con.set_session(readonly=readonly, autocommit=autocommit)
    return con


@contextmanager
def transaction(*, readonly: bool = False):
    """Contexto transaccional: commit al salir, rollback ante excepción."""
    con = connect(readonly=readonly, autocommit=False)
    try:
        yield con
        if readonly:
            con.rollback()
        else:
            con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
