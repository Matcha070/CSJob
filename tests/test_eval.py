import json

import yaml

from eval import run as ev
from jobmarket.extractor.rules import load_skills

SKILLS = load_skills()


def test_score_counts_aliases_as_same_skill_and_splits_language():
    items = [
        {
            "id": "a",
            "title": "t",
            "language": "en",
            "role": "data_analyst",
            "level": "entry",
            "must": ["SQL", "PowerBI"],
            "nice": ["Looker"],
        },
        {"id": "b", "title": "t", "language": "th", "role": "not_tech", "must": [], "nice": []},
    ]
    preds = [
        {
            "role": "data_analyst",
            "level": "mid",
            "skills": {"SQL": "must", "Power BI": "nice", "Python": "unknown"},
        },
        {"role": "not_tech", "level": "senior", "skills": {}},
    ]
    m = ev.score(items, preds, SKILLS)
    assert m["all"]["role_acc"] == 1.0
    assert m["all"]["level_acc"] == 0.0  # not_tech postings are not scored for level
    assert m["all"]["skill_precision"] == round(2 / 3, 3)
    assert m["all"]["skill_recall"] == round(2 / 3, 3)
    assert m["all"]["must_nice_agree"] == 0.5
    assert m["th"]["n"] == 1 and m["en"]["n"] == 1


def test_load_gold_joins_texts_and_labels(tmp_path):
    (tmp_path / "postings.jsonl").write_text(
        json.dumps({"id": "x1", "title": "Data Analyst", "text": "SQL", "language": "en"})
        + "\n"
        + json.dumps({"id": "x2", "title": "Driver", "text": "", "language": "en"})
        + "\n"
    )
    (tmp_path / "labels.yaml").write_text(
        yaml.safe_dump(
            {
                "postings": [
                    {
                        "id": "x1",
                        "role": "data_analyst",
                        "level": "mid",
                        "must": ["SQL"],
                        "nice": [],
                    },
                    {"id": "x2", "skip": True},
                ]
            }
        )
    )
    gold = ev.load_gold(tmp_path)
    assert [g["id"] for g in gold] == ["x1"] and gold[0]["text"] == "SQL"
