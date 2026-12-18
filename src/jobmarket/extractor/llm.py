"""LLM stage of the extractor (FR-3.1 to FR-3.6).

One request per posting to a small model. The answer is constrained by a JSON schema
(structured outputs), checked again by `schema.validate`, retried once, and otherwise
sent to the review queue (extraction_runs.status = 'review').

Current models reject `temperature`, so repeatability comes from the schema plus never
re-sending a posting whose content_hash has not changed (see docs/decisions.md).
Bump PROMPT_VERSION whenever SYSTEM_PROMPT or the request shape changes.
"""

import json
import logging
import os
from dataclasses import dataclass, field
from typing import Any

from jobmarket.extractor import schema
from jobmarket.extractor.rules import RoleDictionary, RuleResult

log = logging.getLogger("jobmarket.extractor.llm")

MODEL = "claude-haiku-5-5"
PROMPT_VERSION = "v1"
# USD per million tokens (Claude Haiku 5.5, prompts under 100K tokens). Thinking tokens are
# billed as output.
PRICE_IN = 0.10
PRICE_OUT = 0.50
MAX_TOKENS = 4000
MAX_TEXT_CHARS = 15000  # long postings are cut here; the end is usually benefits/legal text

SYSTEM_PROMPT = """You read one job posting from Thailand and return structured facts about it.
The posting may be in English, Thai, or both. Answer only from what the posting says.

Fields:
- role_id: the occupation, one of the ids listed in the request. Use not_tech when the job
  is not a technology job (sales, operations, HR, finance, logistics and so on), even if
  the company is a tech company. Judge from the duties, not only the title.
- seniority: intern (internship, trainee, co-op), entry (junior, new graduate, or asks for
  0-2 years), mid (3-4 years, or no level stated and nothing suggests junior or senior),
  senior (5+ years, or senior / staff / principal / lead / manager / head roles).
- years_exp_min: the smallest number of years of work experience the posting asks for;
  null if it does not say.
- english_required: true if the posting asks for English ability (or is for an
  English-speaking team and says so), false if it says English is not needed, else null.
- work_mode: onsite, hybrid or remote if the posting says so, else null.
- skills: every concrete skill, tool, technology, method, certification or spoken
  language the posting asks the candidate to have. requirement is "must" for required
  qualifications and "nice" for preferred / a plus / bonus. Use the shortest common name
  ("Python", "Power BI", "Kubernetes", "English"), one entry per skill, no duplicates.
  Include the skills listed under "Dictionary matches" when the posting really asks for
  them, and add any the dictionary missed. Leave out generic phrases that are not skills
  ("a degree", "good attitude"), the company's own product names, and benefits.
"""


@dataclass
class LlmResult:
    status: str  # ok | review | error
    answer: dict | None
    input_tokens: int = 0
    output_tokens: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def cost_usd(self) -> float:
        return (self.input_tokens * PRICE_IN + self.output_tokens * PRICE_OUT) / 1_000_000


def build_user_message(title: str, text: str, rules: RuleResult, roles: RoleDictionary) -> str:
    role_lines = "\n".join(f"- {r.role_id}: {r.name} ({r.group})" for r in roles.all_roles)
    hits = ", ".join(sorted(rules.skills)) or "(none)"
    body = text if len(text) <= MAX_TEXT_CHARS else text[:MAX_TEXT_CHARS] + "\n[...cut...]"
    return (
        f"Allowed role_id values:\n{role_lines}\n\n"
        f"Dictionary matches: {hits}\n\n"
        f"Job title: {title}\n\nPosting text:\n{body}"
    )


def _text_of(response: Any) -> str:
    return "".join(b.text for b in response.content if getattr(b, "type", None) == "text")


def make_client():
    """Anthropic client, or None when ANTHROPIC_API_KEY is not set (rules-only run)."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None
    import anthropic

    return anthropic.Anthropic()


def extract_llm(
    client: Any, title: str, text: str, rules: RuleResult, roles: RoleDictionary
) -> LlmResult:
    """Ask the model; validate; retry once on an invalid answer; else 'review'."""
    role_ids = roles.ids()
    request = dict(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": build_user_message(title, text, rules, roles)}],
        output_config={
            "effort": "low",
            "format": {"type": "json_schema", "schema": schema.answer_schema(role_ids)},
        },
    )
    result = LlmResult(status="review", answer=None)
    for attempt in (1, 2):
        try:
            response = client.messages.create(**request)
        except Exception as e:  # network / API errors: the SDK already retried
            log.warning("LLM call failed (attempt %s): %s", attempt, e)
            result.errors.append(f"{type(e).__name__}: {e}")
            result.status = "error"
            continue
        result.input_tokens += response.usage.input_tokens
        result.output_tokens += response.usage.output_tokens
        if response.stop_reason != "end_turn":
            result.errors.append(f"stop_reason={response.stop_reason}")
            result.status = "review"
            continue
        try:
            answer = json.loads(_text_of(response))
        except json.JSONDecodeError as e:
            result.errors.append(f"invalid JSON: {e}")
            result.status = "review"
            continue
        problems = schema.validate(answer, role_ids)
        if problems:
            result.errors.extend(problems)
            result.status = "review"
            continue
        result.status, result.answer = "ok", answer
        return result
    return result
