"""Measure the extractor against the hand-labelled gold set (eval/gold/).

    uv run python -m eval.run                 # rules only (free)
    uv run python -m eval.run --llm           # rules + LLM (needs TYPHOON_API_KEY; free API)

Metrics, overall and split by posting language (en / th):
- role accuracy and level accuracy (exact match)
- skills: micro precision / recall / F1 over (posting, skill) pairs, and how often
  must / nice agrees on the skills both sides found
Gold skills are compared by canonical name (aliases are mapped), so "PowerBI" and
"Power BI" count as the same skill. Gold skills outside the dictionary still count:
the extractor gets them right only if the LLM names them (they become candidates).

Each run is saved to eval/results/ and compared with the previous run of the same mode.
Targets (CLAUDE.md): precision >= 0.90, recall >= 0.80, role/level accuracy >= 0.90.
"""

import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import yaml

from jobmarket.extractor import llm
from jobmarket.extractor.rules import extract_rules, load_roles, load_skills, normalize
from jobmarket.extractor.runner import merge

HERE = Path(__file__).resolve().parent
GOLD = HERE / "gold"
RESULTS = HERE / "results"
TARGETS = {"skill_precision": 0.90, "skill_recall": 0.80, "role_acc": 0.90, "level_acc": 0.90}


def load_gold(gold_dir: Path = GOLD) -> list[dict]:
    texts = {}
    for line in (gold_dir / "postings.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            texts[row["id"]] = row
    labels = yaml.safe_load((gold_dir / "labels.yaml").read_text(encoding="utf-8"))["postings"]
    out = []
    for lab in labels:
        if lab.get("skip"):
            continue
        out.append({**texts[lab["id"]], **lab})
    return out


def skill_key(name: str, skills) -> str:
    return skills.lookup(name) or normalize(name)


def predict(item: dict, roles, skills, client) -> dict:
    rules = extract_rules(item["title"], item["text"], roles, skills)
    answer, cost = None, 0.0
    if client is not None and rules.needs_llm:
        res = llm.extract_llm(client, item["title"], item["text"], rules, roles)
        answer, cost = res.answer, res.cost_usd
    m = merge(rules, answer, skills)
    # Candidates wait in skill_candidates and are not tagged on the posting until approved,
    # so only dictionary skills are scored.
    pred_skills = {k: req for k, (req, _) in m.skills.items()}
    # experiment: keep a dictionary skill only when the LLM also listed it
    llm_named = {skills.lookup(x["name"]) for x in (answer or {}).get("skills", [])}
    confirmed = {k: v for k, v in pred_skills.items() if answer is None or k in llm_named}
    soft = {x.name for x in skills.skills if x.category in ("soft_business", "language")}
    soft_confirmed = {
        k: v for k, v in pred_skills.items() if answer is None or k not in soft or k in llm_named
    }
    return {
        "skills_soft_confirmed": soft_confirmed,
        "skills_confirmed": confirmed,
        "candidates": len(m.candidates),
        "role": m.role_id,
        "level": m.seniority,
        "skills": pred_skills,
        "cost": cost,
        "rule_matched": rules.role_id is not None,  # title decided by the dictionary
    }


def score(items: list[dict], preds: list[dict], skills) -> dict:
    groups: dict[str, dict] = defaultdict(lambda: defaultdict(float))
    for item, pred in zip(items, preds, strict=True):
        gold_sk = {skill_key(s, skills): "must" for s in item.get("must") or []}
        gold_sk |= {skill_key(s, skills): "nice" for s in item.get("nice") or []}
        is_tech = item["role"] != "not_tech"
        keys = ["all", item.get("language") or "en"]
        if pred.get("rule_matched"):
            keys.append("rule_matched")
        for g in keys:
            c = groups[g]
            c["n"] += 1
            c["role_ok"] += pred["role"] == item["role"]
            if is_tech:  # level is only labelled for tech postings
                c["level_n"] += 1
                c["level_ok"] += pred["level"] == item.get("level")
            tp = gold_sk.keys() & pred["skills"].keys()
            c["tp"] += len(tp)
            c["fp"] += len(pred["skills"].keys() - gold_sk.keys())
            c["fn"] += len(gold_sk.keys() - pred["skills"].keys())
            c["req_n"] += sum(pred["skills"][k] != "unknown" for k in tp)
            c["req_ok"] += sum(pred["skills"][k] == gold_sk[k] for k in tp)
    out = {}
    for g, c in groups.items():
        p = c["tp"] / (c["tp"] + c["fp"]) if c["tp"] + c["fp"] else 0.0
        r = c["tp"] / (c["tp"] + c["fn"]) if c["tp"] + c["fn"] else 0.0
        out[g] = {
            "n": int(c["n"]),
            "role_acc": round(c["role_ok"] / c["n"], 3),
            "level_acc": round(c["level_ok"] / c["level_n"], 3) if c["level_n"] else None,
            "skill_precision": round(p, 3),
            "skill_recall": round(r, 3),
            "skill_f1": round(2 * p * r / (p + r), 3) if p + r else 0.0,
            "must_nice_agree": round(c["req_ok"] / c["req_n"], 3) if c["req_n"] else None,
        }
    return out


def errors(items: list[dict], preds: list[dict], skills, limit: int = 15) -> list[str]:
    lines = []
    for item, pred in zip(items, preds, strict=True):
        gold = {skill_key(s, skills) for s in (item.get("must") or []) + (item.get("nice") or [])}
        fp, fn = sorted(pred["skills"].keys() - gold), sorted(gold - pred["skills"].keys())
        bad_role = pred["role"] != item["role"]
        bad_level = item["role"] != "not_tech" and pred["level"] != item.get("level")
        if bad_role or bad_level or fp or fn:
            lines.append(
                f"[{item['id']}] {item['title'][:60]}"
                + (f" | role {pred['role']} != {item['role']}" if bad_role else "")
                + (f" | level {pred['level']} != {item.get('level')}" if bad_level else "")
                + (f" | extra {fp}" if fp else "")
                + (f" | missed {fn}" if fn else "")
            )
    return lines[:limit] + ([f"... {len(lines) - limit} more"] if len(lines) > limit else [])


def previous(mode: str) -> dict | None:
    runs = sorted(RESULTS.glob(f"*-{mode}.json"))
    return json.loads(runs[-1].read_text()) if runs else None


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--llm", action="store_true", help="include the LLM stage")
    ap.add_argument("--no-save", action="store_true")
    ap.add_argument("--errors", type=int, default=15, help="how many error lines to show")
    args = ap.parse_args(argv)
    mode = "llm" if args.llm else "rules"
    client = llm.make_client() if args.llm else None
    if args.llm and client is None:
        sys.exit("TYPHOON_API_KEY is not set")

    roles, skills = load_roles(), load_skills()
    items = load_gold()
    preds = [predict(it, roles, skills, client) for it in items]
    metrics = score(items, preds, skills)
    if args.llm:
        alt = [p | {"skills": p["skills_confirmed"]} for p in preds]
        metrics["llm_confirmed"] = score(items, alt, skills)["all"]
        alt = [p | {"skills": p["skills_soft_confirmed"]} for p in preds]
        metrics["soft_confirmed"] = score(items, alt, skills)["all"]
    cost = sum(p["cost"] for p in preds)
    n_cand = sum(p["candidates"] for p in preds)
    prev = previous(mode)

    print(
        f"mode={mode} prompt={llm.PROMPT_VERSION if args.llm else '-'} cost=${cost:.4f}"
        f" new skill candidates={n_cand} (not scored)"
    )
    cols = ["n", "role_acc", "level_acc", "skill_precision", "skill_recall", "skill_f1"]
    cols.append("must_nice_agree")
    print(f"{'':13}" + "".join(f"{c:>17}" for c in cols))
    for g in ("all", "en", "th", "rule_matched", "llm_confirmed", "soft_confirmed"):
        if g not in metrics:
            continue
        row = metrics[g]
        cells = []
        for c in cols:
            v = row[c]
            was = (prev or {}).get("metrics", {}).get(g, {}).get(c)
            delta = f" ({v - was:+.2f})" if isinstance(v, float) and isinstance(was, float) else ""
            cells.append(f"{'-' if v is None else v}{delta}")
        print(f"{g:13}" + "".join(f"{x:>17}" for x in cells))
    if metrics.get("th", {}).get("n", 0) < 20:
        print("note: fewer than 20 Thai postings in the gold set; Thai numbers are not reliable")
    overall = metrics["all"]
    missed = [k for k, t in TARGETS.items() if (overall.get(k) or 0) < t]
    print("targets met" if not missed else f"below target: {', '.join(missed)}")
    print("rule_matched = postings whose title the dictionary classified (no LLM needed for role)")
    if args.llm:
        print("llm_confirmed = all postings, dictionary skills kept only if the LLM listed them")
        print("soft_confirmed = same, but only for soft skills and languages")
    print("\nfirst errors:")
    print("\n".join(errors(items, preds, skills, limit=args.errors)) or "(none)")

    if not args.no_save:
        RESULTS.mkdir(exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        (RESULTS / f"{stamp}-{mode}.json").write_text(
            json.dumps(
                {
                    "mode": mode,
                    "model": llm.MODEL if args.llm else None,
                    "prompt_version": llm.PROMPT_VERSION if args.llm else None,
                    "cost_usd": round(cost, 4),
                    "metrics": metrics,
                },
                indent=1,
            )
        )


if __name__ == "__main__":
    main()
