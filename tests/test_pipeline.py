"""Pipeline tests against a real Postgres. Set TEST_DATABASE_URL to run them, e.g.
postgresql://jobmarket:jobmarket@localhost:5432/jobmarket_test (the DB is wiped)."""

import os

import pytest

from jobmarket.models import JobPosting

psycopg = pytest.importorskip("psycopg")
URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL not set")

COMPANIES = [
    {"name": "Acme", "source_system": "greenhouse", "board_token": "acme", "industry": "x"},
    {"name": "Broken", "source_system": "lever", "board_token": "broken", "industry": "x"},
]


def job(i: str, title: str = "Data Engineer", loc: str = "Bangkok, Thailand", **kw) -> JobPosting:
    return JobPosting(
        source_system=kw.pop("system", "greenhouse"),
        source_job_id=i,
        company_name=kw.pop("company", "Acme"),
        title=title,
        location=loc,
        description_html=kw.pop("html", "<p>Python, SQL. Email hr@acme.co.th</p>"),
        raw={"id": i},
        **kw,
    )


@pytest.fixture
def conn():
    from jobmarket import db

    with psycopg.connect(URL) as c:
        c.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
        db.migrate(c)
        yield c


def fake_fetcher(data: dict):
    def fetch(src):
        if src.source_system == "lever":
            raise RuntimeError("boom")
        return data.get(src.source_system, [])

    return fetch


def run(conn, data):
    from jobmarket.pipeline import run as _run

    return _run(conn, fake_fetcher(data), companies=COMPANIES)


def counts(conn):
    return conn.execute("SELECT count(*), count(*) FILTER (WHERE is_open) FROM postings").fetchone()


def test_run_is_idempotent_and_filters_thailand(conn):
    data = {
        "greenhouse": [job("1"), job("2", "Backend Engineer"), job("3", loc="Singapore")],
        "workable_search": [job("w1", system="workable_search", company="CXG", loc="Remote")],
    }
    run(conn, data)
    run(conn, data)  # same data again -> no new rows
    assert counts(conn) == (3, 3)  # Singapore dropped, workable_search kept
    # raw kept only for Thai postings that are new or changed: 3 on run 1, none on run 2
    assert conn.execute("SELECT count(*) FROM raw_postings").fetchone()[0] == 3
    r = conn.execute(
        "SELECT status, sources_failed, new_postings FROM pipeline_runs ORDER BY run_id"
    ).fetchall()
    assert r == [("partial", 1, 3), ("partial", 1, 0)]  # lever fails, run goes on


def test_missing_posting_is_closed_and_reopens(conn):
    run(conn, {"greenhouse": [job("1"), job("2", "QA Engineer")]})
    run(conn, {"greenhouse": [job("1")]})
    assert counts(conn) == (2, 1)
    run(conn, {"greenhouse": [job("1"), job("2", "QA Engineer")]})
    assert counts(conn) == (2, 2)


def test_failed_source_does_not_close_its_postings(conn):
    from jobmarket.pipeline import run as _run

    run(conn, {"greenhouse": [job("1")]})

    def all_fail(src):
        raise RuntimeError("down")

    _run(conn, all_fail, companies=COMPANIES)
    assert counts(conn) == (1, 1)
    assert (
        conn.execute("SELECT status FROM pipeline_runs ORDER BY run_id DESC LIMIT 1").fetchone()[0]
        == "failed"
    )


def test_duplicates_same_title_within_30_days(conn):
    run(conn, {"greenhouse": [job("1"), job("2"), job("3", "ML Engineer")]})
    dups = conn.execute(
        "SELECT source_job_id, duplicate_of IS NOT NULL FROM postings ORDER BY source_job_id"
    ).fetchall()
    assert dups == [("1", False), ("2", True), ("3", False)]


def test_changed_posting_gets_new_raw_row(conn):
    run(conn, {"greenhouse": [job("1")]})
    run(conn, {"greenhouse": [job("1", html="<p>Now also Spark</p>")]})
    assert conn.execute("SELECT count(*) FROM raw_postings").fetchone()[0] == 2


def test_clean_layer_has_no_contacts_and_null_salary(conn):
    run(conn, {"greenhouse": [job("1")]})
    text, smin = conn.execute("SELECT description_text, salary_min_thb FROM postings").fetchone()
    assert "hr@acme" not in text
    assert smin is None
