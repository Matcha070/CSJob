import json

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


def response(answer, finish="stop", text=None):
    body = text if text is not None else json.dumps(answer)
    return {
        "choices": [{"message": {"role": "assistant", "content": body}, "finish_reason": finish}],
        "usage": {"prompt_tokens": 1000, "completion_tokens": 200},
    }


class FakeClient:
    def __init__(self, *responses):
        self._responses = list(responses)
        self.requests = []

    def chat(self, payload):
        self.requests.append(payload)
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
    assert req["model"] == llm.MODEL and req["temperature"] == 0
    user = req["messages"][1]["content"]
    assert "- not_tech:" in user and "- data_analyst:" in user
    assert "Dictionary matches: Excel, SQL" in user
    assert res.input_tokens == 1000 and res.output_tokens == 200
    assert res.cost_usd == 0  # free Typhoon API


def test_parse_answer_tolerates_fences_and_text():
    assert llm.parse_answer('```json\n{"a": 1}\n```') == {"a": 1}
    assert llm.parse_answer('Here it is: {"a": 1} done') == {"a": 1}


def test_retry_once_then_ok():
    client = FakeClient(response(None, text="not json"), response(GOOD))
    res = llm.extract_llm(client, "t", "x", RULES, ROLES)
    assert res.status == "ok" and len(client.requests) == 2
    assert res.input_tokens == 2000  # both attempts are billed


def test_two_bad_answers_go_to_review():
    client = FakeClient(
        response({**GOOD, "role_id": "astronaut"}), response(None, finish="length", text="{")
    )
    res = llm.extract_llm(client, "t", "x", RULES, ROLES)
    assert res.status == "review" and res.answer is None and res.errors


def test_api_error_is_error_not_review():
    client = FakeClient(llm.LlmError("boom"), llm.LlmError("boom"))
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


def test_merge_year_bands_beat_llm_level():
    rules = extract_rules(
        "Data Analyst", "Requires 2-5 years of experience with SQL", ROLES, SKILLS
    )
    m = merge(rules, {**GOOD, "role_id": "data_analyst", "seniority": "mid"}, SKILLS)
    assert m.seniority == "entry"  # 2 years -> entry (CLAUDE.md), not the LLM's mid


def test_merge_llm_not_tech_drops_skills():
    rules = extract_rules("Store Manager", "Excel", ROLES, SKILLS)
    m = merge(rules, {**GOOD, "role_id": "not_tech"}, SKILLS)
    assert m.role_id == "not_tech" and m.skills == {} and m.candidates == []


def test_typhoon_client_posts_chat_completion(monkeypatch):
    import io
    import urllib.request

    sent = {}

    def fake_urlopen(req, timeout):
        sent["url"], sent["auth"] = req.full_url, req.headers["Authorization"]
        sent["body"] = json.loads(req.data)
        return io.BytesIO(json.dumps(response(GOOD)).encode())

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    out = llm.TyphoonClient("k").chat({"model": "m", "messages": []})
    assert out["choices"][0]["finish_reason"] == "stop"
    assert sent["url"] == llm.API_URL and sent["auth"] == "Bearer k"


def test_make_client_needs_key(monkeypatch):
    monkeypatch.delenv("TYPHOON_API_KEY", raising=False)
    assert llm.make_client() is None
    monkeypatch.setenv("TYPHOON_API_KEY", "k")
    assert isinstance(llm.make_client(), llm.TyphoonClient)
