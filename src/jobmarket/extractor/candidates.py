"""Review queue for skills the LLM found outside skills.yaml (FR-3.7).

A person decides each candidate; nothing is added to the dictionary automatically.

    uv run python -m jobmarket.extractor.candidates             # go through pending ones
    uv run python -m jobmarket.extractor.candidates --list
    uv run python -m jobmarket.extractor.candidates --approve "Apache Iceberg" --category data_cloud
    uv run python -m jobmarket.extractor.candidates --map "PySpark SQL" --to "Apache Spark"
    uv run python -m jobmarket.extractor.candidates --reject "good attitude"

approve: adds a new skill to skills.yaml.  map: adds the text as an alias of an existing
skill.  Both then tag existing postings that mention it (method = dictionary), so the
numbers do not wait for the postings to change.
"""

import argparse
import json
import re
from pathlib import Path

import psycopg

from jobmarket import db
from jobmarket.extractor.rules import NOT_TECH, SKILLS_YAML, load_roles, load_skills, normalize
from jobmarket.extractor.runner import sync_dictionaries

CATEGORIES = (
    "programming",
    "database_sql",
    "bi_viz",
    "data_cloud",
    "ml_ai",
    "network",
    "security",
    "iot_embedded",
    "soft_business",
    "language",
)


def _q(text: str) -> str:
    """Quote for a YAML flow sequence (JSON strings are valid YAML)."""
    return json.dumps(text, ensure_ascii=False)


def add_skill(name: str, category: str, path: Path = SKILLS_YAML) -> None:
    if category not in CATEGORIES:
        raise ValueError(f"category must be one of {CATEGORIES}")
    if load_skills(path).lookup(name):
        raise ValueError(f"{name!r} is already in the dictionary")
    text = path.read_text(encoding="utf-8").rstrip("\n")
    marker = "  # --- approved from skill_candidates"
    if marker not in text:
        text += f"\n\n{marker} " + "-" * (88 - len(marker) - 1)
    text += f"\n  - {{name: {_q(name)}, category: {category}, aliases: []}}\n"
    path.write_text(text, encoding="utf-8")


def add_alias(alias: str, canonical: str, path: Path = SKILLS_YAML) -> None:
    if load_skills(path).lookup(alias):
        raise ValueError(f"{alias!r} is already in the dictionary")
    lines = path.read_text(encoding="utf-8").split("\n")
    name_rx = re.compile(r"^  - \{name: (\"[^\"]*\"|[^,]+),")
    for i, line in enumerate(lines):
        m = name_rx.match(line)
        if m and (json.loads(m[1]) if m[1].startswith('"') else m[1]) == canonical:
            if "aliases: []" in line:
                lines[i] = line.replace("aliases: []", f"aliases: [{_q(alias)}]", 1)
            else:
                lines[i] = line.replace("aliases: [", f"aliases: [{_q(alias)}, ", 1)
            path.write_text("\n".join(lines), encoding="utf-8")
            return
    raise ValueError(f"no skill named {canonical!r} in {path.name}")


def backfill(conn: psycopg.Connection, canonical: str, path: Path = SKILLS_YAML) -> int:
    """Tag existing tech postings that mention the skill. Returns rows added."""
    skills = load_skills(path)
    sync_dictionaries(conn, load_roles(), skills)
    skill = next(s for s in skills.skills if s.name == canonical)
    rows = conn.execute(
        """SELECT posting_id, title || E'\\n' || coalesce(description_text, '') FROM postings
           WHERE duplicate_of IS NULL AND role_id IS DISTINCT FROM %s""",
        (NOT_TECH,),
    ).fetchall()
    added = 0
    for posting_id, text in rows:
        if skill.regex and skill.regex.search(text):
            cur = conn.execute(
                """INSERT INTO posting_skills (posting_id, skill_id, requirement, method)
                   SELECT %s, skill_id, 'unknown', 'dictionary' FROM skills
                   WHERE canonical_name = %s ON CONFLICT DO NOTHING""",
                (posting_id, canonical),
            )
            added += cur.rowcount
    return added


def decide(conn: psycopg.Connection, text: str, status: str, skill: str | None = None) -> None:
    cur = conn.execute(
        """UPDATE skill_candidates SET status = %s, decided_at = now(),
                  mapped_skill_id = (SELECT skill_id FROM skills WHERE canonical_name = %s)
           WHERE normalized = %s""",
        (status, skill, normalize(text)),
    )
    if cur.rowcount == 0:
        raise ValueError(f"no candidate {text!r}")


def approve(
    conn, text: str, category: str, name: str | None = None, path: Path = SKILLS_YAML
) -> int:
    name = name or text.strip()
    add_skill(name, category, path)
    added = backfill(conn, name, path)
    decide(conn, text, "approved", name)
    conn.commit()
    return added


def map_to(conn, text: str, canonical: str, path: Path = SKILLS_YAML) -> int:
    add_alias(text.strip(), canonical, path)
    added = backfill(conn, canonical, path)
    decide(conn, text, "mapped", canonical)
    conn.commit()
    return added


def reject(conn, text: str) -> None:
    decide(conn, text, "rejected")
    conn.commit()


def pending(conn, limit: int = 50) -> list[tuple]:
    return conn.execute(
        """SELECT c.raw_text, c.seen_count, p.title FROM skill_candidates c
           LEFT JOIN postings p ON p.posting_id = c.example_posting_id
           WHERE c.status = 'pending' ORDER BY c.seen_count DESC, c.raw_text LIMIT %s""",
        (limit,),
    ).fetchall()


def interactive(conn) -> None:
    print("a = approve as new skill, m = map to existing skill, r = reject, s = skip, q = quit")
    for raw, seen, title in pending(conn, 1000):
        answer = input(f"\n{raw!r}  (seen {seen}x, e.g. in {title!r})  [a/m/r/s/q] ").strip()
        try:
            if answer == "q":
                return
            if answer == "a":
                cat = input(f"  category {CATEGORIES}: ").strip()
                name = input(f"  canonical name [{raw}]: ").strip() or raw
                print(f"  added; tagged {approve(conn, raw, cat, name)} postings")
            elif answer == "m":
                target = input("  existing skill name: ").strip()
                print(f"  mapped; tagged {map_to(conn, raw, target)} postings")
            elif answer == "r":
                reject(conn, raw)
        except (ValueError, StopIteration) as e:
            conn.rollback()
            print(f"  not done: {e}")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--approve", metavar="TEXT")
    ap.add_argument("--category", choices=CATEGORIES)
    ap.add_argument("--name", help="canonical name for --approve (default: the text)")
    ap.add_argument("--map", metavar="TEXT")
    ap.add_argument("--to", metavar="SKILL")
    ap.add_argument("--reject", metavar="TEXT")
    args = ap.parse_args(argv)
    with db.connect() as conn:
        db.migrate(conn)
        if args.list:
            for raw, seen, title in pending(conn):
                print(f"{seen:>4}  {raw}   (e.g. {title})")
        elif args.approve:
            if not args.category:
                ap.error("--approve needs --category")
            print(f"tagged {approve(conn, args.approve, args.category, args.name)} postings")
        elif args.map:
            if not args.to:
                ap.error("--map needs --to")
            print(f"tagged {map_to(conn, args.map, args.to)} postings")
        elif args.reject:
            reject(conn, args.reject)
        else:
            interactive(conn)


if __name__ == "__main__":
    main()
