"""Postgres helpers: connection, migrations, company sync."""

import os
from pathlib import Path

import psycopg
import yaml

ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS = ROOT / "migrations"
COMPANIES_YAML = ROOT / "config" / "companies.yaml"


def load_dotenv(path: Path = ROOT / ".env") -> None:
    """Read KEY=VALUE lines from .env into os.environ (no extra dependency)."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


def connect(url: str | None = None) -> psycopg.Connection:
    load_dotenv()
    url = url or os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set (see .env.example)")
    return psycopg.connect(url)


def migrate(conn: psycopg.Connection) -> None:
    for sql_file in sorted(MIGRATIONS.glob("*.sql")):
        conn.execute(sql_file.read_text())
    conn.commit()


def load_companies(path: Path = COMPANIES_YAML) -> list[dict]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))["companies"]


def sync_companies(conn: psycopg.Connection, companies: list[dict]) -> None:
    """Upsert companies.yaml into `companies`. Rows missing from the file become inactive,
    except workable_search companies, which the collector adds from search results."""
    names = []
    for c in companies:
        conn.execute(
            """
            INSERT INTO companies (name, source_system, board_token, industry, active)
            VALUES (%s, %s, %s, %s, true)
            ON CONFLICT (source_system, name) DO UPDATE
              SET board_token = EXCLUDED.board_token, industry = EXCLUDED.industry, active = true
            """,
            (c["name"], c["source_system"], c.get("board_token"), c.get("industry")),
        )
        names.append((c["source_system"], c["name"]))
    conn.execute(
        """
        UPDATE companies SET active = false
        WHERE source_system <> 'workable_search'
          AND (source_system, name) NOT IN (SELECT * FROM unnest(%s::text[], %s::text[]))
        """,
        ([s for s, _ in names], [n for _, n in names]),
    )
