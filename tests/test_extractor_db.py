"""Extractor against a real Postgres (same TEST_DATABASE_URL rule as test_pipeline.py)."""

import os

import pytest

from tests.test_extractor_llm import GOOD, FakeClient, response
from tests.test_pipeline import COMPANIES, fake_fetcher, job

psycopg = pytest.importorskip("psycopg")
URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL not set")


@pytest.fixture
def conn():
    from jobmarket import db

    with psycopg.connect(URL) as c:
        c.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
        db.migrate(c)
        yield c


def collect(conn, jobs):
    from jobmarket.pipeline import run

    return run(conn, fake_fetcher({"greenhouse": jobs}), companies=COMPANIES)


JOBS = [
    job("1", "Data Specialist", html="<p>SQL and Excel. 1 year of experience.</p>"),
    job("2", "Sales Manager", html="<p>Excel, English</p>"),
    job("3", "Senior Data Engineer", html="<p>Python, Spark, AWS</p>"),
]


def extract(conn, client, run_id=None):
    from jobmarket.extractor.runner import run_extraction

    return run_extraction(conn, client, run_id=run_id)


def by_title(conn):
    return {
        r[0]: r[1:]
        for r in conn.execute(
            """SELECT title, role_id, role_method, seniority, extracted_hash = content_hash
               FROM postings"""
        ).fetchall()
    }


def skills_of(conn, title):
    return dict(
        conn.execute(
            """SELECT s.canonical_name, ps.requirement || '/' || ps.method
               FROM posting_skills ps JOIN skills s USING (skill_id)
               JOIN postings p USING (posting_id) WHERE p.title = %s""",
            (title,),
        ).fetchall()
    )


def test_rules_only_then_llm_later(conn):
    collect(conn, JOBS)
    stats = extract(conn, None)
    assert stats.processed == 3 and stats.llm_calls == 0
    rows = by_title(conn)
    assert rows["Sales Manager"] == ("not_tech", "rule", "senior", True)  # done, no LLM needed
    assert rows["Senior Data Engineer"] == ("data_engineer", "rule", "senior", None)  # waits
    assert rows["Data Specialist"][0] is None  # ambiguous title, waits for LLM
    assert skills_of(conn, "Senior Data Engineer") == {
        "Python": "unknown/dictionary",
        "Apache Spark": "unknown/dictionary",
        "AWS": "unknown/dictionary",
    }
    assert skills_of(conn, "Sales Manager") == {}

    # with a client, only the two unfinished postings go to the LLM
    client = FakeClient(response(GOOD), response({**GOOD, "role_id": "data_engineer"}))
    stats = extract(conn, client)
    assert stats.processed == 2 and stats.llm_calls == 2
    assert by_title(conn)["Data Specialist"] == ("data_analyst", "llm", "entry", True)
    assert skills_of(conn, "Data Specialist")["Power BI"] == "nice/llm"
    cand = conn.execute("SELECT normalized, seen_count, status FROM skill_candidates").fetchall()
    assert cand == [("quantum basket weaving", 2, "pending")]  # seen in both answers

    # nothing changed -> nothing is sent again
    assert extract(conn, FakeClient()).processed == 0


def test_changed_content_is_extracted_again_and_cost_logged(conn):
    run_id = collect(conn, JOBS[:1])
    extract(conn, FakeClient(response(GOOD)), run_id=run_id)
    changed = [job("1", "Data Specialist", html="<p>SQL, Tableau.</p>")]
    run_id = collect(conn, changed)
    stats = extract(conn, FakeClient(response(GOOD)), run_id=run_id)
    assert stats.processed == 1
    runs = conn.execute(
        "SELECT model, prompt_version, status FROM extraction_runs ORDER BY extraction_id"
    ).fetchall()
    assert runs == [("claude-haiku-5-5", "v1", "ok")] * 2
    cost = conn.execute("SELECT llm_cost_usd FROM pipeline_runs WHERE run_id = %s", (run_id,))
    assert float(cost.fetchone()[0]) > 0


def test_review_queue_and_api_errors(conn):
    collect(conn, JOBS[:1])
    bad = response({**GOOD, "role_id": "astronaut"})
    extract(conn, FakeClient(bad, bad))
    status = conn.execute("SELECT status FROM extraction_runs").fetchall()
    assert status == [("review",)]
    assert by_title(conn)["Data Specialist"][3] is True  # not re-sent every week

    collect(conn, [job("1", "Data Specialist", html="<p>new text</p>")])
    extract(conn, FakeClient(RuntimeError("down"), RuntimeError("down")))
    assert by_title(conn)["Data Specialist"][3] is None  # API error -> retry next run
