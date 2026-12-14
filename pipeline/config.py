"""Konfigurasi environment dan konstanta pipeline Medallion."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
GEN_AI_DIR = ROOT_DIR / "gen-ai"
MIGRATION_SQL_PATH = (
    ROOT_DIR / "backend" / "database" / "migrations" / "002_medallion_schema.sql"
)

# Load .env tanpa menimpa environment variable yang sudah diset oleh sistem/cron
for env_path in (ROOT_DIR / ".env", ROOT_DIR / "backend" / ".env", GEN_AI_DIR / ".env"):
    if env_path.exists():
        load_dotenv(env_path, override=False)

ACTOR_ID: str = os.getenv("APIFY_ACTOR_ID", "compass/google-maps-reviews-scraper")
MAIN_PLACE_ID: str = os.getenv("MAIN_PLACE_ID", "ChIJHzk2Xk_71y0RP_-DtaUrqB8")
MIN_CONFIDENCE: float = float(os.getenv("ABSA_MIN_CONFIDENCE", "0.7"))
BATCH_SIZE: int = int(os.getenv("APIFY_MAX_REVIEWS", "100"))
MODEL_VERSION: str = os.getenv("ABSA_MODEL_VERSION", "v1.0")
APIFY_TOKEN: str = os.getenv("APIFY_API_TOKEN") or os.getenv("APIFY_TOKEN", "")

DEFAULT_CSV_DIR = Path(
    os.getenv("APIFY_CSV_DIR", "/home/abanggga/Projects/Dicoding_CP")
)
DEFAULT_CSV_FILES: tuple[str, ...] = (
    "Bakso Lintang.csv",
    "Bakso Kantor Pos.csv",
    "Bakso Lain.csv",
    "Bakso Mas Roy.csv",
    "Bakso Pratama.csv",
    "Bakso Yahmin.csv",
    "bakso pitung.csv",
)


def get_default_csv_paths(csv_dir: Path = DEFAULT_CSV_DIR) -> list[Path]:
    """Kembalikan daftar path CSV Apify yang tersedia di direktori seed."""
    return [csv_dir / name for name in DEFAULT_CSV_FILES if (csv_dir / name).exists()]


@dataclass(frozen=True)
class DbConfig:
    host: str = os.getenv("PGHOST", "localhost")
    port: int = int(os.getenv("PGPORT", "5432"))
    dbname: str = os.getenv("PGDATABASE", "lintang_bakso_db")
    user: str = os.getenv("PGUSER", "lintang_admin")
    password: str = os.getenv("PGPASSWORD", "")

    def to_conninfo(self) -> dict[str, object]:
        return {
            "host": self.host,
            "port": self.port,
            "dbname": self.dbname,
            "user": self.user,
            "password": self.password,
        }
