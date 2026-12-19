"""Run dbt with the connection taken from DATABASE_URL.

    uv run python -m jobmarket.transform [build|run|test ...]   (default: build)

dbt-postgres has no URL setting, so this fills DBT_HOST / DBT_USER / ... from DATABASE_URL
and runs dbt in the repo's dbt/ folder with dbt/profiles.yml.
"""

import os
import subprocess
import sys
from urllib.parse import parse_qs, unquote, urlparse

from jobmarket.db import ROOT, load_dotenv

DBT_DIR = ROOT / "dbt"


def dbt_env_from_url(url: str) -> dict[str, str]:
    """postgresql://user:pass@host:port/db?sslmode=require -> DBT_* env vars."""
    u = urlparse(url)
    if u.scheme not in ("postgres", "postgresql"):
        raise ValueError(f"not a Postgres URL: scheme {u.scheme!r}")
    env = {
        "DBT_HOST": u.hostname or "localhost",
        "DBT_PORT": str(u.port or 5432),
        "DBT_USER": unquote(u.username or ""),
        "DBT_PASSWORD": unquote(u.password or ""),
        "DBT_DBNAME": u.path.lstrip("/") or "postgres",
    }
    sslmode = parse_qs(u.query).get("sslmode")
    if sslmode:
        env["DBT_SSLMODE"] = sslmode[0]
    return env


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise SystemExit("DATABASE_URL is not set (see .env.example)")
    args = (argv if argv is not None else sys.argv[1:]) or ["build"]
    env = {**os.environ, **dbt_env_from_url(url)}
    cmd = ["dbt", *args, "--project-dir", str(DBT_DIR), "--profiles-dir", str(DBT_DIR)]
    return subprocess.call(cmd, env=env, cwd=DBT_DIR)


if __name__ == "__main__":
    raise SystemExit(main())
