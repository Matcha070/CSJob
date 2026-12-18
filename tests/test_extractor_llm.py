import json
from types import SimpleNamespace

from jobmarket.extractor import llm, schema
from jobmarket.extractor.rules import extract_rules, load_roles, load_skills
from jobmarket.extractor.runner import merge

ROLES = load_roles()
SKILLS = load_skills()

GOOD = {
    "role_id": "data_analyst",
    "seniority": "entry",
    "years_exp_min": 1,
    "english_required": True,
    "work_mode": "hybrid",
    "skills": [
        {"name": "SQL", "requirement": "must"},
        {"name": "PowerBI", "requirement": "nice"},
        {"name": "Looker Studio", "requirement": "nice"},
        {"name": "Quantum Basket Weaving", "requirement": "nice"},
    ],
}


def response(answer, stop="end_turn", text=None):
    body = text if text is not None else json.dumps(answer)
    return SimpleNamespace(
        content=[
            SimpleNamespace(type="thinking", thinking=""),
            SimpleNamespace(type="text", text=body),
        ],
        usage=SimpleNamespace(input_tokens=1000, output_tokens=200),
        stop_reason=stop,
    )


class FakeClient:
    def __init__(self, *responses):
        self._responses = list(responses)
        self.requests = []
        self.messages = self

    def create(self, **kw):
        self.requests.append(kw)
        r = self._responses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


RULES = extract_rules("Data Specialist", "SQL and Excel. 1 year experience.", ROLES, SKILLS)


def test_schema_accepts_good_answer_and_rejects_bad():
    ids = ROLES.ids()
    assert schema.validate(GOOD, ids) == []
    assert schema.validate({**GOOD, "role_id": "astronaut"}, ids)
    assert schema.validate({**GOOD, "seniority": "guru"}, ids)
    assert schema.validate({**GOOD, "years_exp_min": -1}, ids)
    assert schema.validate({**GOOD, "skills": [{"name": "SQL"}]}, ids)
    assert schema.validate({k: v for k, v in GOOD.items() if k != "work_mode"}, ids)
    assert schema.validate({**GOOD, "extra": 1}, ids)


def test_request_shape():
    client = FakeClient(response(GOOD))
    res = llm.extract_llm(client, "Data Specialist", "SQL and Excel", RULES, ROLES)
    assert res.status == "ok" and res.answer == GOOD
    req = client.requests[0]
    assert req["model"] == llm.MODEL
    assert "temperature" not in req  # current models reject sampling parameters
    assert req["output_config"]["format"]["type"] == "json_schema"
    enum = req["output_config"]["format"]["schema"]["properties"]["role_id"]["enum"]
    assert "not_tech" in enum and "data_analyst" in enum
    assert "Dictionary matches: Excel, SQL" in req["messages"][0]["content"]
    assert res.cost_usd == (1000 * 0.10 + 200 * 0.50) / 1e6


def test_retry_once_then_ok():
    client = FakeClient(response(None, text="not json"), response(GOOD))
    res = llm.extract_llm(client, "t", "x", RULES, ROLES)
    assert res.status == "ok" and len(client.requests) == 2
    assert res.input_tokens == 2000  # both attempts are billed


def test_two_bad_answers_go_to_review():
    client = FakeClient(
        response({**GOOD, "role_id": "astronaut"}), response(None, stop="max_tokens", text="{")
    )
    res = llm.extract_llm(client, "t", "x", RULES, ROLES)
    assert res.status == "review" and res.answer is None and res.errors


def test_api_error_is_error_not_review():
    client = FakeClient(RuntimeError("boom"), RuntimeError("boom"))
    res = llm.extract_llm(client, "t", "x", RULES, ROLES)
    assert res.status == "error"


def test_long_text_is_cut():
    msg = llm.build_user_message("t", "a" * (llm.MAX_TEXT_CHARS + 50), RULES, ROLES)
    assert "[...cut...]" in msg


def test_merge_rules_and_llm():
    m = merge(RULES, GOOD, SKILLS)
    assert (m.role_id, m.role_method) == ("data_analyst", "llm")  # title was ambiguous
    assert m.seniority == "entry" and m.years_exp_min == 1
    assert m.english_required is True and m.work_mode == "hybrid"
    assert m.skills["SQL"] == ("must", "dictionary")
    assert m.skills["Excel"] == ("unknown", "dictionary")  # LLM did not mention it
    assert m.skills["Power BI"] == ("nice", "llm")
    assert m.skills["Looker"] == ("nice", "llm")
    assert m.candidates == ["Quantum Basket Weaving"]


def test_merge_keeps_clear_title_role_and_level():
    rules = extract_rules("Senior Data Engineer", "Python", ROLES, SKILLS)
    m = merge(rules, {**GOOD, "role_id": "data_analyst", "seniority": "mid"}, SKILLS)
    assert (m.role_id, m.role_method, m.seniority) == ("data_engineer", "rule", "senior")


def test_merge_llm_not_tech_drops_skills():
    rules = extract_rules("Store Manager", "Excel", ROLES, SKILLS)
    m = merge(rules, {**GOOD, "role_id": "not_tech"}, SKILLS)
    assert m.role_id == "not_tech" and m.skills == {} and m.candidates == []
