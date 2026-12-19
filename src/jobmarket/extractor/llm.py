"""LLM stage of the extractor (FR-3.1 to FR-3.6), using Typhoon (SCB 10X).

Typhoon's API is OpenAI-compatible (POST /v1/chat/completions), so it is called with the
standard library; no extra dependency. https://docs.opentyphoon.ai/en/api-reference/

One request per posting, temperature 0. The API has no JSON-schema mode, so the prompt
asks for one JSON object, `schema.validate` checks it, a bad answer is retried once, and
then the posting goes to the review queue (extraction_runs.status = 'review').
Bump PROMPT_VERSION whenever SYSTEM_PROMPT or the request shape changes.
"""

import json
import logging
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any

from jobmarket.extractor import schema
from jobmarket.extractor.rules import RoleDictionary, RuleResult

log = logging.getLogger("jobmarket.extractor.llm")

API_URL = "https://api.opentyphoon.ai/v1/chat/completions"
MODEL = "typhoon-v2.5-30b-a3b-instruct"
PROMPT_VERSION = "v4"
# The free Typhoon API costs nothing; keep the prices here so cost reports stay honest
# if the project moves to a paid host. USD per million tokens.
PRICE_IN = 0.0
PRICE_OUT = 0.0
# Typhoon allows 8192 tokens for prompt + answer together.
MAX_TOKENS = 1500
MAX_TEXT_CHARS = 9000  # longer postings are cut; the end is usually benefits/legal text
MIN_INTERVAL = 0.35  # seconds between calls; the free tier allows 5 req/s, 200 req/min

SYSTEM_PROMPT = """You read one job posting from Thailand and return structured facts about it.
The posting may be in English, Thai, or both. Answer only from what the posting says.

Reply with ONE JSON object and nothing else (no markdown, no explanation), exactly:
{"role_id": "...", "seniority": "...", "years_exp_min": null, "english_required": null,
 "work_mode": null, "skills": [{"name": "...", "requirement": "must"}]}

Fields:
- role_id: the occupation, one of the ids listed in the request. Use not_tech when the job
  is not a technology job (sales, operations, HR, finance, logistics and so on), even if
  the company is a tech company. Judge from the duties, not only the title.
  An analyst, planner or specialist whose work is operations, finance, logistics, risk,
  fraud, privacy/legal or business planning is not_tech, even when it uses Excel, SQL or
  dashboards. business_analyst means turning business needs into requirements for IT
  systems or software.
- seniority: "intern" (internship, trainee, co-op), "entry" (junior, new graduate, or asks
  for 0-2 years), "mid" (3-4 years, or no level stated and nothing suggests junior or
  senior), "senior" (5+ years, or senior / staff / principal / lead / manager / head roles).
- years_exp_min: the smallest number of years of work experience asked for, as a number;
  null if the posting does not say.
- english_required: true if the posting asks for English ability (or says the team works
  in English), false if it says English is not needed, else null.
- work_mode: "onsite", "hybrid" or "remote" if the posting says so, else null.
- skills: every concrete skill, tool, technology, method, certification or spoken
  language the posting asks the candidate to have. requirement is "must" for required
  qualifications and "nice" for preferred / a plus / bonus. Use the shortest common
  English name ("Python", "Power BI", "Kubernetes", "English"), one entry per skill, no
  duplicates. Include the skills under "Dictionary matches" when the posting really asks
  for them, and add any the dictionary missed. Take skills only from what the candidate
  must or should bring (requirements / qualifications); a tool named only in the duties,
  the team or the company description does not count. Leave out generic phrases that are
  not skills ("a degree", "good attitude"), fields of study ("degree in Statistics"), the
  company's own product names, and benefits.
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


class LlmError(Exception):
    pass


class TyphoonClient:
    """Minimal chat-completions client with a polite gap between calls and retry on 429/5xx."""

    def __init__(self, api_key: str, url: str = API_URL, retries: int = 3, timeout: float = 90):
        self.api_key, self.url, self.retries, self.timeout = api_key, url, retries, timeout
        self._last = 0.0

    def chat(self, payload: dict) -> dict:
        body = json.dumps(payload).encode()
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        for attempt in range(self.retries + 1):
            gap = time.monotonic() - self._last
            if gap < MIN_INTERVAL:
                time.sleep(MIN_INTERVAL - gap)
            self._last = time.monotonic()
            req = urllib.request.Request(self.url, data=body, headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                detail = e.read().decode("utf-8", "replace")[:300]
                if (e.code != 429 and e.code < 500) or attempt == self.retries:
                    raise LlmError(f"HTTP {e.code}: {detail}") from e
            except (urllib.error.URLError, TimeoutError) as e:
                if attempt == self.retries:
                    raise LlmError(str(e)) from e
            time.sleep(5 * (attempt + 1))
        raise LlmError("retries exhausted")


def make_client() -> TyphoonClient | None:
    """Typhoon client, or None when TYPHOON_API_KEY is not set (rules-only run)."""
    key = os.environ.get("TYPHOON_API_KEY")
    return TyphoonClient(key) if key else None


def build_user_message(title: str, text: str, rules: RuleResult, roles: RoleDictionary) -> str:
    role_lines = "\n".join(f"- {r.role_id}: {r.name} ({r.group})" for r in roles.all_roles)
    hits = ", ".join(sorted(rules.skills)) or "(none)"
    body = text if len(text) <= MAX_TEXT_CHARS else text[:MAX_TEXT_CHARS] + "\n[...cut...]"
    return (
        f"Allowed role_id values:\n{role_lines}\n\n"
        f"Dictionary matches: {hits}\n\n"
        f"Job title: {title}\n\nPosting text:\n{body}"
    )


_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.I)


def parse_answer(content: str) -> Any:
    """JSON from the reply; tolerates a ```json fence or text around one object."""
    text = _FENCE.sub("", content.strip())
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start < 0 or end <= start:
            raise
        return json.loads(text[start : end + 1])


def extract_llm(
    client: Any, title: str, text: str, rules: RuleResult, roles: RoleDictionary
) -> LlmResult:
    """Ask the model; validate; retry once on an invalid answer; else 'review'."""
    role_ids = roles.ids()
    payload = {
        "model": MODEL,
        "temperature": 0,
        "max_tokens": MAX_TOKENS,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_message(title, text, rules, roles)},
        ],
    }
    result = LlmResult(status="review", answer=None)
    for attempt in (1, 2):
        try:
            response = client.chat(payload)
        except LlmError as e:  # the client already retried 429/5xx
            log.warning("LLM call failed (attempt %s): %s", attempt, e)
            result.errors.append(str(e))
            result.status = "error"
            continue
        usage = response.get("usage") or {}
        result.input_tokens += usage.get("prompt_tokens", 0)
        result.output_tokens += usage.get("completion_tokens", 0)
        choice = (response.get("choices") or [{}])[0]
        if choice.get("finish_reason") not in ("stop", None):
            result.errors.append(f"finish_reason={choice.get('finish_reason')}")
            result.status = "review"
            continue
        try:
            answer = parse_answer((choice.get("message") or {}).get("content") or "")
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
