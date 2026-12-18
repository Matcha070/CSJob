"""Run the extractor over postings and write the results (rules first, then the LLM).

Usage:
    uv run python -m jobmarket.extractor [--limit 20] [--no-llm] [--force]

A posting is (re)processed only when its content_hash differs from extracted_hash, so
unchanged postings never go to the LLM twice. Without TYPHOON_API_KEY (or with
--no-llm) only the rules run; extracted_hash stays empty for postings that still need
the LLM, so the next run with a key picks them up.
"""

import argparse
import logging
from dataclasses import dataclass

import psycopg
from psycopg.types.json import Jsonb

from jobmarket import db
from jobmarket.extractor import llm
from jobmarket.extractor.rules import (
    NOT_TECH,
    RoleDictionary,
    RuleResult,
    SkillDictionary,
    extract_rules,
    load_roles,
    load_skills,
    normalize,
)

log = logging.getLogger("jobmarket.extractor")


@dataclass
class ExtractStats:
    processed: int = 0
    llm_calls: int = 0
    review: int = 0
    errors: int = 0
    candidates: int = 0
    cost_usd: float = 0.0


def sync_dictionaries(
    conn: psycopg.Connection, roles: RoleDictionary, skills: SkillDictionary
) -> None:
    """Upsert roles.yaml and skills.yaml into `roles` / `skills`."""
    for r in roles.all_roles:
        conn.execute(
            """INSERT INTO roles (role_id, name, role_group, depth) VALUES (%s, %s, %s, %s)
               ON CONFLICT (role_id) DO UPDATE
                 SET name = EXCLUDED.name, role_group = EXCLUDED.role_group,
                     depth = EXCLUDED.depth""",
            (r.role_id, r.name, r.group, r.depth),
        )
    for s in skills.skills:
        conn.execute(
            """INSERT INTO skills (canonical_name, category, aliases, active)
               VALUES (%s, %s, %s, true)
               ON CONFLICT (canonical_name) DO UPDATE
                 SET category = EXCLUDED.category, aliases = EXCLUDED.aliases, active = true""",
            (s.name, s.category, s.aliases),
        )
    conn.execute(
        "UPDATE skills SET active = false WHERE NOT (canonical_name = ANY(%s))",
        ([s.name for s in skills.skills],),
    )


@dataclass
class Merged:
    role_id: str | None
    role_method: str | None
    seniority: str | None
    years_exp_min: float | None
    english_required: bool | None
    work_mode: str | None
    skills: dict[str, tuple[str, str]]  # canonical -> (requirement, method)
    candidates: list[str]


def merge(rules: RuleResult, answer: dict | None, skills: SkillDictionary) -> Merged:
    """Rules win where they are confident (role from a clear title, level from the title);
    the LLM fills in the rest. LLM skills outside the dictionary become candidates."""
    role_id, role_method = (rules.role_id, "rule") if rules.role_id else (None, None)
    out = Merged(
        role_id=role_id,
        role_method=role_method,
        seniority=rules.level,
        years_exp_min=rules.years_exp_min,
        english_required=None,
        work_mode=None,
        skills={name: ("unknown", "dictionary") for name in rules.skills},
        candidates=[],
    )
    if answer is None:
        return out
    if out.role_id is None:
        out.role_id, out.role_method = answer["role_id"], "llm"
    # title first, then the project's year bands (CLAUDE.md), then the LLM's guess
    out.seniority = rules.level or answer["seniority"]
    if answer["years_exp_min"] is not None:
        out.years_exp_min = answer["years_exp_min"]
    out.english_required = answer["english_required"]
    out.work_mode = answer["work_mode"]
    for item in answer["skills"]:
        canonical = skills.lookup(item["name"])
        if canonical is None:
            out.candidates.append(item["name"].strip())
        elif canonical in out.skills:
            out.skills[canonical] = (item["requirement"], out.skills[canonical][1])
        else:
            out.skills[canonical] = (item["requirement"], "llm")
    if out.role_id == NOT_TECH:
        out.skills, out.candidates = {}, []
    return out


def write_result(
    conn: psycopg.Connection, posting_id: int, m: Merged, done_hash: str | None
) -> int:
    """Write one posting's fields + skills. Returns number of candidates recorded."""
    conn.execute(
        """UPDATE postings SET role_id = %s, role_method = %s, seniority = %s, years_exp_min = %s,
                  english_required = %s, work_mode = %s, extracted_hash = %s
           WHERE posting_id = %s""",
        (
            m.role_id,
            m.role_method,
            m.seniority,
            m.years_exp_min,
            m.english_required,
            m.work_mode,
            done_hash,
            posting_id,
        ),
    )
    conn.execute("DELETE FROM posting_skills WHERE posting_id = %s", (posting_id,))
    for name, (requirement, method) in m.skills.items():
        conn.execute(
            """INSERT INTO posting_skills (posting_id, skill_id, requirement, method)
               SELECT %s, skill_id, %s, %s FROM skills WHERE canonical_name = %s""",
            (posting_id, requirement, method, name),
        )
    seen = set()
    for raw in m.candidates:
        key = normalize(raw)
        if not key or key in seen:
            continue
        seen.add(key)
        conn.execute(
            """INSERT INTO skill_candidates (raw_text, normalized, example_posting_id)
               VALUES (%s, %s, %s)
               ON CONFLICT (normalized) DO UPDATE
                 SET seen_count = skill_candidates.seen_count + 1, last_seen = now()""",
            (raw, key, posting_id),
        )
    return len(seen)


def log_extraction(
    conn, posting_id, run_id, content_hash, method, res: llm.LlmResult | None, rules
):
    conn.execute(
        """INSERT INTO extraction_runs (posting_id, run_id, content_hash, method, model,
                  prompt_version, status, input_tokens, output_tokens, cost_usd, result, error)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
        (
            posting_id,
            run_id,
            content_hash,
            method,
            llm.MODEL if res else None,
            llm.PROMPT_VERSION if res else None,
            res.status if res else "ok",
            res.input_tokens if res else 0,
            res.output_tokens if res else 0,
            res.cost_usd if res else 0,
            Jsonb(
                res.answer
                if res and res.answer
                else {
                    "role_id": rules.role_id,
                    "role_status": rules.role_status,
                    "skills": sorted(rules.skills),
                }
            ),
            "; ".join(res.errors)[:2000] if res and res.errors else None,
        ),
    )


def pending_postings(conn: psycopg.Connection, limit: int | None, force: bool) -> list[tuple]:
    sql = """SELECT posting_id, title, coalesce(description_text, ''), content_hash FROM postings
             WHERE duplicate_of IS NULL"""
    if not force:
        sql += " AND extracted_hash IS DISTINCT FROM content_hash"
    sql += " ORDER BY posting_id"
    if limit:
        sql += f" LIMIT {int(limit)}"
    return conn.execute(sql).fetchall()


def run_extraction(
    conn: psycopg.Connection,
    client=None,
    run_id: int | None = None,
    limit: int | None = None,
    force: bool = False,
) -> ExtractStats:
    if force and client is None:
        # a rules-only pass would wipe LLM fields of finished postings
        raise ValueError("--force needs the LLM (set TYPHOON_API_KEY, drop --no-llm)")
    roles, skills = load_roles(), load_skills()
    sync_dictionaries(conn, roles, skills)
    conn.commit()
    stats = ExtractStats()
    for posting_id, title, text, chash in pending_postings(conn, limit, force):
        rules = extract_rules(title, text, roles, skills)
        res = None
        if rules.needs_llm and client is not None:
            res = llm.extract_llm(client, title, text, rules, roles)
            stats.llm_calls += 1
            stats.cost_usd += res.cost_usd
            stats.review += res.status == "review"
            stats.errors += res.status == "error"
        if res is not None and res.status == "error":
            # API trouble: keep the rules result, retry the LLM next run
            merged, done = merge(rules, None, skills), None
        else:
            merged = merge(rules, res.answer if res else None, skills)
            # Finished when the LLM answered (ok or review queue) or no LLM was needed
            done = chash if (res is not None or not rules.needs_llm) else None
        stats.candidates += write_result(conn, posting_id, merged, done)
        log_extraction(conn, posting_id, run_id, chash, "llm" if res else "rules", res, rules)
        conn.commit()
        stats.processed += 1
    if run_id is not None:
        conn.execute(
            "UPDATE pipeline_runs SET llm_cost_usd = llm_cost_usd + %s WHERE run_id = %s",
            (round(stats.cost_usd, 4), run_id),
        )
        conn.commit()
    log.info(
        "extracted %s postings | LLM calls %s, review %s, errors %s | candidates %s | $%.4f",
        stats.processed,
        stats.llm_calls,
        stats.review,
        stats.errors,
        stats.candidates,
        stats.cost_usd,
    )
    return stats


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--limit", type=int, help="max postings to process")
    ap.add_argument("--no-llm", action="store_true", help="rules only")
    ap.add_argument("--force", action="store_true", help="reprocess postings even if unchanged")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    with db.connect() as conn:
        db.migrate(conn)
        client = None if args.no_llm else llm.make_client()
        if client is None and not args.no_llm:
            log.warning("TYPHOON_API_KEY not set: running rules only")
        stats = run_extraction(conn, client, limit=args.limit, force=args.force)
    print(
        f"processed {stats.processed} | LLM calls {stats.llm_calls} | review {stats.review} | "
        f"errors {stats.errors} | candidates {stats.candidates} | cost ${stats.cost_usd:.4f}"
    )
