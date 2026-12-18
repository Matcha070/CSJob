"""JSON schema for the LLM answer (FR-3.5), and a validator that does not need extra packages.

The same schema is sent to the API as `output_config.format`, so the model is constrained
to it; `validate` checks again on our side, because a cut-off answer (max_tokens) or a
refusal can still come back malformed.
"""

LEVELS = ["intern", "entry", "mid", "senior"]
WORK_MODES = ["onsite", "hybrid", "remote"]
REQUIREMENTS = ["must", "nice"]


def _nullable(schema: dict) -> dict:
    return {"anyOf": [schema, {"type": "null"}]}


def answer_schema(role_ids: list[str]) -> dict:
    return {
        "type": "object",
        "properties": {
            "role_id": {"type": "string", "enum": role_ids},
            "seniority": {"type": "string", "enum": LEVELS},
            "years_exp_min": _nullable({"type": "number"}),
            "english_required": _nullable({"type": "boolean"}),
            "work_mode": _nullable({"type": "string", "enum": WORK_MODES}),
            "skills": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "requirement": {"type": "string", "enum": REQUIREMENTS},
                    },
                    "required": ["name", "requirement"],
                    "additionalProperties": False,
                },
            },
        },
        "required": [
            "role_id",
            "seniority",
            "years_exp_min",
            "english_required",
            "work_mode",
            "skills",
        ],
        "additionalProperties": False,
    }


def validate(answer: object, role_ids: list[str]) -> list[str]:
    """Return a list of problems; empty means the answer is valid."""
    if not isinstance(answer, dict):
        return ["answer is not an object"]
    errors = []
    expected = set(answer_schema(role_ids)["required"])
    if missing := expected - answer.keys():
        errors.append(f"missing keys: {sorted(missing)}")
    if extra := answer.keys() - expected:
        errors.append(f"unexpected keys: {sorted(extra)}")
    if answer.get("role_id") not in role_ids:
        errors.append(f"role_id not allowed: {answer.get('role_id')!r}")
    if answer.get("seniority") not in LEVELS:
        errors.append(f"seniority not allowed: {answer.get('seniority')!r}")
    years = answer.get("years_exp_min")
    if years is not None and (
        isinstance(years, bool) or not isinstance(years, int | float) or not 0 <= years <= 40
    ):
        errors.append(f"years_exp_min out of range: {years!r}")
    if answer.get("english_required") not in (True, False, None):
        errors.append("english_required must be true, false or null")
    if answer.get("work_mode") not in (*WORK_MODES, None):
        errors.append(f"work_mode not allowed: {answer.get('work_mode')!r}")
    skills = answer.get("skills")
    if not isinstance(skills, list):
        errors.append("skills must be a list")
    else:
        for i, s in enumerate(skills):
            if (
                not isinstance(s, dict)
                or set(s) != {"name", "requirement"}
                or not isinstance(s.get("name"), str)
                or not s["name"].strip()
                or s.get("requirement") not in REQUIREMENTS
            ):
                errors.append(f"skills[{i}] is malformed: {s!r}")
    return errors
