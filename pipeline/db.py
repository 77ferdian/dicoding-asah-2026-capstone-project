"""Helper koneksi PostgreSQL untuk pipeline Medallion."""

from __future__ import annotations

from pathlib import Path

import psycopg

from pipeline.config import MIGRATION_SQL_PATH, DbConfig


def get_connection(config: DbConfig | None = None) -> psycopg.Connection:
    """Buat koneksi PostgreSQL dengan autocommit=False."""
    cfg = config or DbConfig()
    return psycopg.connect(**cfg.to_conninfo(), autocommit=False)


def run_migration(
    conn: psycopg.Connection, sql_path: Path = MIGRATION_SQL_PATH
) -> None:
    """Jalankan skrip migrasi DDL Medallion schema."""
    sql = Path(sql_path).read_text(encoding="utf-8")
    with conn.cursor() as cur:
        cur.execute(sql)
    conn.commit()
