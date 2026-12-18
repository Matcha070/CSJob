"""Weekly pipeline: collect -> raw -> clean -> postings, logged in pipeline_runs.

Then runs the extractor (roles, levels, skills) on new or changed postings.

Usage:
    uv run python -m jobmarket.pipeline [--limit 20] [--only greenhouse:agoda ...] [--no-extract]
"""

import argparse
import json
import logging
import os
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field

import psycopg
from psycopg.types.json import Jsonb

from jobmarket import db
from jobmarket.cleaner import clean, is_thailand
from jobmarket.connectors import get_connector
from jobmarket.extractor import llm
from jobmarket.extractor.runner import run_extraction
from jobmarket.http import HttpClient
from jobmarket.models import JobPosting

log = logging.getLogger("jobmarket.pipeline")

WORKABLE_LOCATION = "Thailand"
DEDUP_DAYS = 30
DROP_ALERT = 0.5  # FR-6.2: alert when open postings fall by more than 50%


@dataclass
class Source:
    """One fetch: an ATS board, a careers page, or the Workable search."""

    source_system: str
    board_token: str | None
    company_id: int | None  # None for workable_search (company comes from each item)
    company_name: str | None

    @property
    def key(self) -> str:
        return f"{self.source_system}:{self.board_token}"


@dataclass
class RunStats:
    sources_ok: int = 0
    sources_failed: int = 0
    fetched: int = 0
    new: int = 0
    closed: int = 0
    open: int = 0
    errors: list[dict] = field(default_factory=list)


# fetcher(source) -> list of JobPosting; injectable for tests
Fetcher = Callable[[Source], list[JobPosting]]


def default_fetcher(client: HttpClient, limit: int | None = None) -> Fetcher:
    def fetch(src: Source) -> list[JobPosting]:
        mod = get_connector(src.source_system, src.board_token)
        token = WORKABLE_LOCATION if src.source_system == "workable_search" else src.board_token
        items = mod.fetch(token, client)
        if limit:
            items = items[:limit]
        return [mod.parse(it, src.company_name) for it in items]

    return fetch


def list_sources(conn: psycopg.Connection, only: list[str] | None = None) -> list[Source]:
    rows = conn.execute(
        """SELECT company_id, name, source_system, board_token FROM companies
           WHERE active AND source_system <> 'workable_search' ORDER BY company_id"""
    ).fetchall()
    sources = [Source(r[2], r[3], r[0], r[1]) for r in rows]
    sources.append(Source("workable_search", None, None, None))
    if only:
        sources = [s for s in sources if s.key in only or s.source_system in only]
    return sources


def company_id_for(conn: psycopg.Connection, src: Source, p: JobPosting) -> int:
    if src.company_id is not None:
        return src.company_id
    row = conn.execute(
        """INSERT INTO companies (name, source_system) VALUES (%s, 'workable_search')
           ON CONFLICT (source_system, name) DO UPDATE SET active = true
           RETURNING company_id""",
        (p.company_name,),
    ).fetchone()
    return row[0]


def upsert_posting(conn: psycopg.Connection, company_id: int, p: JobPosting) -> tuple[bool, bool]:
    """Insert or refresh one clean posting. Returns (is_new, content_changed)."""
    c = clean(p)
    prev = conn.execute(
        """SELECT content_hash FROM postings
           WHERE source_system = %s AND company_id = %s AND source_job_id = %s""",
        (p.source_system, company_id, p.source_job_id),
    ).fetchone()
    row = conn.execute(
        """
        INSERT INTO postings (company_id, source_system, source_job_id, title, location, url,
            description_text, content_hash, language, department, employment_type,
            seniority_hint, is_remote, posted_at, salary_min_thb, salary_max_thb, salary_text,
            first_seen, last_seen, is_open)
        VALUES (%(company_id)s, %(source_system)s, %(source_job_id)s, %(title)s, %(location)s,
            %(url)s, %(description_text)s, %(content_hash)s, %(language)s, %(department)s,
            %(employment_type)s, %(seniority_hint)s, %(is_remote)s, %(posted_at)s,
            %(salary_min_thb)s, %(salary_max_thb)s, %(salary_text)s, now(), now(), true)
        ON CONFLICT (source_system, company_id, source_job_id) DO UPDATE SET
            title = EXCLUDED.title, location = EXCLUDED.location, url = EXCLUDED.url,
            description_text = EXCLUDED.description_text, content_hash = EXCLUDED.content_hash,
            language = EXCLUDED.language, department = EXCLUDED.department,
            employment_type = EXCLUDED.employment_type, seniority_hint = EXCLUDED.seniority_hint,
            is_remote = EXCLUDED.is_remote, posted_at = EXCLUDED.posted_at,
            salary_min_thb = EXCLUDED.salary_min_thb, salary_max_thb = EXCLUDED.salary_max_thb,
            salary_text = EXCLUDED.salary_text, last_seen = now(), is_open = true
        RETURNING (xmax = 0) AS inserted
        """,
        c
        | {
            "company_id": company_id,
            "source_system": p.source_system,
            "source_job_id": p.source_job_id,
        },
    ).fetchone()
    return bool(row[0]), prev is not None and prev[0] != c["content_hash"]


def close_missing(
    conn: psycopg.Connection, run_started, company_ids: list[int], system: str
) -> int:
    """Postings of a source that answered this run but were not in it are closed (FR-1.4)."""
    cur = conn.execute(
        """UPDATE postings SET is_open = false
           WHERE is_open AND source_system = %s AND company_id = ANY(%s) AND last_seen < %s""",
        (system, company_ids, run_started),
    )
    return cur.rowcount


def mark_duplicates(conn: psycopg.Connection) -> None:
    """FR-2.4: same company + same title, first seen within 30 days -> keep the oldest."""
    conn.execute(
        f"""
        UPDATE postings p SET duplicate_of = k.posting_id
        FROM postings k
        WHERE p.duplicate_of IS NULL AND k.duplicate_of IS NULL
          AND k.company_id = p.company_id
          AND lower(regexp_replace(k.title, '\\s+', ' ', 'g'))
              = lower(regexp_replace(p.title, '\\s+', ' ', 'g'))
          AND k.posting_id < p.posting_id
          AND p.first_seen - k.first_seen <= interval '{DEDUP_DAYS} days'
        """
    )


def run(
    conn: psycopg.Connection,
    fetcher: Fetcher,
    only: list[str] | None = None,
    companies: list[dict] | None = None,
    close: bool = True,
) -> int:
    """One pipeline run. close=False skips closing missing postings (used with --limit,
    where most postings are left out on purpose)."""
    db.sync_companies(conn, companies if companies is not None else db.load_companies())
    run_id, started = conn.execute(
        "INSERT INTO pipeline_runs DEFAULT VALUES RETURNING run_id, started_at"
    ).fetchone()
    conn.commit()
    stats = RunStats()

    for src in list_sources(conn, only):
        try:
            postings = fetcher(src)
        except Exception as e:  # FR-1.5: log and move on
            log.warning("source %s failed: %s", src.key, e)
            stats.sources_failed += 1
            stats.errors.append({"source": src.key, "error": str(e)[:300]})
            conn.rollback()
            continue
        seen_companies: set[int] = set() if src.company_id is None else {src.company_id}
        for p in postings:
            if not p.company_name:
                continue
            cid = company_id_for(conn, src, p)
            seen_companies.add(cid)
            stats.fetched += 1
            if not is_thailand(p):
                continue
            inserted, changed = upsert_posting(conn, cid, p)
            stats.new += inserted
            if inserted or changed:
                # Raw is kept for Thai postings when new or changed, so the free-tier
                # database does not fill up with identical weekly copies.
                conn.execute(
                    """INSERT INTO raw_postings (run_id, company_id, source_system,
                           source_job_id, payload) VALUES (%s, %s, %s, %s, %s)
                       ON CONFLICT (run_id, source_system, source_job_id) DO NOTHING""",
                    (run_id, cid, p.source_system, p.source_job_id, Jsonb(p.raw)),
                )
        if src.source_system == "workable_search":
            seen_companies = {
                r[0]
                for r in conn.execute(
                    "SELECT company_id FROM companies WHERE source_system = 'workable_search'"
                )
            }
        if close:
            stats.closed += close_missing(conn, started, list(seen_companies), src.source_system)
        stats.sources_ok += 1
        conn.commit()
        log.info("%s: %d postings", src.key, len(postings))

    mark_duplicates(conn)
    stats.open = conn.execute(
        "SELECT count(*) FROM postings WHERE is_open AND duplicate_of IS NULL"
    ).fetchone()[0]
    status = (
        "success" if not stats.sources_failed else ("partial" if stats.sources_ok else "failed")
    )
    conn.execute(
        """UPDATE pipeline_runs SET finished_at = now(), status = %s, sources_ok = %s,
               sources_failed = %s, fetched_postings = %s, open_postings = %s,
               new_postings = %s, closed_postings = %s, errors = %s
           WHERE run_id = %s""",
        (
            status,
            stats.sources_ok,
            stats.sources_failed,
            stats.fetched,
            stats.open,
            stats.new,
            stats.closed,
            Jsonb(stats.errors),
            run_id,
        ),
    )
    conn.commit()
    alert_if_needed(conn, run_id, status, stats)
    return run_id


def alert_if_needed(conn: psycopg.Connection, run_id: int, status: str, stats: RunStats) -> None:
    prev = conn.execute(
        """SELECT open_postings FROM pipeline_runs
           WHERE run_id < %s AND status IN ('success', 'partial') ORDER BY run_id DESC LIMIT 1""",
        (run_id,),
    ).fetchone()
    problems = []
    if status == "failed":
        problems.append("ทุกแหล่งดึงไม่สำเร็จ")
    elif stats.sources_failed:
        problems.append(f"ดึงไม่สำเร็จ {stats.sources_failed} แหล่ง")
    if prev and prev[0] and stats.open < prev[0] * (1 - DROP_ALERT):
        problems.append(f"ประกาศที่เปิดอยู่ลดจาก {prev[0]} เหลือ {stats.open}")
    if problems:
        notify(f"CSJob pipeline run {run_id} ({status}): " + "; ".join(problems))


def notify(message: str) -> None:
    log.warning(message)
    url = os.environ.get("DISCORD_WEBHOOK_URL")
    if not url:
        return
    body = json.dumps({"content": message}).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=15)
    except Exception as e:  # alerting must never break the run
        log.warning("Discord alert failed: %s", e)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--limit", type=int, help="max postings per source (small test runs)")
    ap.add_argument("--only", nargs="*", help="sources to run, e.g. greenhouse:agoda lever")
    ap.add_argument("--delay", type=float, default=1.0, help="seconds between requests")
    ap.add_argument("--no-extract", action="store_true", help="skip the M2 extractor step")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    with db.connect() as conn:
        db.migrate(conn)
        fetcher = default_fetcher(HttpClient(delay=args.delay), args.limit)
        run_id = run(conn, fetcher, args.only, close=not args.limit)
        if not args.no_extract:
            client = llm.make_client()
            if client is None:
                log.warning("ANTHROPIC_API_KEY not set: extractor runs rules only")
            run_extraction(conn, client, run_id=run_id, limit=args.limit)
        row = conn.execute(
            """SELECT status, sources_ok, sources_failed, fetched_postings, open_postings,
                      new_postings, closed_postings FROM pipeline_runs WHERE run_id = %s""",
            (run_id,),
        ).fetchone()
    print(
        f"run {run_id}: {row[0]} | sources ok {row[1]} failed {row[2]} | fetched {row[3]} | "
        f"open {row[4]} new {row[5]} closed {row[6]}"
    )


if __name__ == "__main__":
    main()
