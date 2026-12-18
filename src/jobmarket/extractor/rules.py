"""Dictionary stage of the extractor (FR-3.1 to FR-3.3, rules part).

Everything here is deterministic and free: role from the job title, level from the title
and the years of experience asked for, and skills by matching skills.yaml aliases.
What the rules cannot decide (vague titles, must/nice, skills outside the dictionary)
is left to the LLM stage.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
ROLES_YAML = ROOT / "config" / "roles.yaml"
SKILLS_YAML = ROOT / "config" / "skills.yaml"

LEVELS = ("intern", "entry", "mid", "senior")
NOT_TECH = "not_tech"

# A match must not be glued to another Latin letter/digit; Thai letters around it are fine,
# because Thai text often has no space before an English word ("ใช้Python ได้").
_LEFT = r"(?<![A-Za-z0-9_+#.])"
_RIGHT = r"(?![A-Za-z0-9_+#])"


def _ci(pattern: str) -> re.Pattern:
    return re.compile(pattern, re.I)


# --- Roles ---------------------------------------------------------------------------------
@dataclass
class Role:
    role_id: str
    name: str
    group: str
    depth: str
    patterns: list[re.Pattern]


@dataclass
class RoleDictionary:
    roles: list[Role]
    not_tech: list[re.Pattern]
    ambiguous: list[re.Pattern]
    not_tech_role: Role

    @property
    def all_roles(self) -> list[Role]:
        return [*self.roles, self.not_tech_role]

    def ids(self) -> list[str]:
        return [r.role_id for r in self.all_roles]


def load_roles(path: Path = ROLES_YAML) -> RoleDictionary:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    roles = [
        Role(r["id"], r["name"], r["group"], r["depth"], [_ci(p) for p in r["title"]])
        for r in data["roles"]
    ]
    nt = data["not_tech_role"]
    return RoleDictionary(
        roles=roles,
        not_tech=[_ci(p) for p in data["not_tech"]],
        ambiguous=[_ci(p) for p in data["ambiguous"]],
        not_tech_role=Role(nt["id"], nt["name"], nt["group"], nt["depth"], []),
    )


def _main_title(title: str) -> str:
    """'Data Engineer - Payments (Bangkok based)' -> 'Data Engineer'."""
    return re.split(r"\s[-–|]\s|\(|,", title, maxsplit=1)[0].strip()


def classify_title(title: str, roles: RoleDictionary) -> tuple[str | None, str]:
    """Return (role_id, status). status is matched | not_tech | ambiguous | unmatched.

    The part before ' - ' or '(' is checked first, so a team name after the dash
    ('Data Analyst - Marketing') does not decide the role.
    """
    title = " ".join(title.split())
    main = _main_title(title)
    candidates = [main, title] if main and main != title else [title]
    for t in candidates:
        if any(p.search(t) for p in roles.ambiguous):
            return None, "ambiguous"
        if any(p.search(t) for p in roles.not_tech):
            return NOT_TECH, "not_tech"
        for role in roles.roles:
            if any(p.search(t) for p in role.patterns):
                return role.role_id, "matched"
    return None, "unmatched"


# --- Level -----------------------------------------------------------------------------
INTERN = _ci(r"\bintern(ship)?\b|\btrainee\b|\bco-?op\b|นักศึกษาฝึกงาน|ฝึกงาน|สหกิจ")
ENTRY = _ci(
    r"\bjunior\b|\bjr\.?(?![a-z])|\bgraduate\b|new grad|\bentry\b|fresh(er|-grad| grad)?\b"
    r"|associate engineer|เด็กจบใหม่|จบใหม่"
)
SENIOR = _ci(
    r"\bsenior\b|\bsr\.?(?![a-z])|\bstaff\b|\bprincipal\b|\blead\b|\bhead\b|\bdirector\b"
    r"|\bmanager\b|\bvp\b|\bchief\b|\barchitect\b|\bexpert\b|\bsupervisor\b"
)
MID = _ci(r"\bmid(-| )?level\b|\b(engineer|developer|analyst|scientist) (ii|2)\b")


def level_from_title(title: str) -> str | None:
    if INTERN.search(title):
        return "intern"
    if ENTRY.search(title):
        return "entry"
    if SENIOR.search(title):
        return "senior"
    if MID.search(title):
        return "mid"
    return None


# "3+ years", "2-4 years", "at least 5 years", "minimum of 1 year", "ประสบการณ์ 2 ปี",
# "ประสบการณ์อย่างน้อย 3 ปี", "1-3 ปี"
_YEARS_EN = _ci(
    r"(\d{1,2}(?:\.\d)?)\s*(?:\+|or more)?\s*(?:(?:-|–|to)\s*\d{1,2}\s*)?\+?\s*(?:years?|yrs?)\b"
)
_YEARS_TH = re.compile(r"(\d{1,2})\s*(?:(?:-|–|ถึง)\s*\d{1,2}\s*)?\+?\s*ปี")
_EXP_CONTEXT = _ci(r"experience|exp\b|ประสบการณ์|track record|background|working in|worked")


def years_from_text(text: str) -> float | None:
    """Smallest 'N years' figure that sits next to an experience phrase, else None."""
    found: list[float] = []
    for rx in (_YEARS_EN, _YEARS_TH):
        for m in rx.finditer(text):
            window = text[max(0, m.start() - 80) : m.end() + 60]
            if _EXP_CONTEXT.search(window):
                value = float(m.group(1))
                if value <= 30:
                    found.append(value)
    return min(found) if found else None


def level_from_years(years: float | None) -> str | None:
    """CLAUDE.md: entry = 0-2 years. Project default: mid = 3-4, senior = 5+."""
    if years is None:
        return None
    if years <= 2:
        return "entry"
    if years < 5:
        return "mid"
    return "senior"


# --- Skills ----------------------------------------------------------------------------
@dataclass
class Skill:
    name: str
    category: str
    aliases: list[str]
    regex: re.Pattern | None  # None when the skill has nothing to match on


def _skill_regex(entry: dict) -> re.Pattern | None:
    words = list(entry.get("aliases") or [])
    if entry.get("match_name", True):
        words.insert(0, entry["name"])
    parts = [_LEFT + re.escape(w).replace(r"\ ", r"\s+") + _RIGHT for w in words]
    parts += list(entry.get("patterns") or [])
    if not parts:
        return None
    flags = 0 if entry.get("case_sensitive") else re.I
    return re.compile("|".join(f"(?:{p})" for p in parts), flags)


def normalize(text: str) -> str:
    return " ".join(text.lower().split())


@dataclass
class SkillDictionary:
    skills: list[Skill]
    _lookup: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for s in self.skills:
            for w in [s.name, *s.aliases]:
                self._lookup.setdefault(normalize(w), s.name)

    def find(self, text: str) -> set[str]:
        """Canonical names of every dictionary skill mentioned in text."""
        return {s.name for s in self.skills if s.regex is not None and s.regex.search(text)}

    def lookup(self, name: str) -> str | None:
        """Map a skill name the LLM gave to a canonical name, or None if unknown."""
        hit = self._lookup.get(normalize(name))
        if hit:
            return hit
        found = self.find(name)
        return found.pop() if len(found) == 1 else None


def load_skills(path: Path = SKILLS_YAML) -> SkillDictionary:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return SkillDictionary(
        [
            Skill(e["name"], e["category"], list(e.get("aliases") or []), _skill_regex(e))
            for e in data["skills"]
        ]
    )


# --- One posting -------------------------------------------------------------------------
@dataclass
class RuleResult:
    role_id: str | None
    role_status: str  # matched | not_tech | ambiguous | unmatched
    title_level: str | None
    years_exp_min: float | None
    skills: set[str]

    @property
    def needs_llm(self) -> bool:
        """not_tech postings stop here; everything else goes to the LLM for must/nice,
        extra skills and the other fields (and for the role when the title was unclear)."""
        return self.role_status != "not_tech"

    @property
    def level(self) -> str | None:
        return self.title_level or level_from_years(self.years_exp_min)


def extract_rules(
    title: str, text: str, roles: RoleDictionary, skills: SkillDictionary
) -> RuleResult:
    role_id, status = classify_title(title, roles)
    found = skills.find(f"{title}\n{text}") if status != "not_tech" else set()
    return RuleResult(
        role_id=role_id,
        role_status=status,
        title_level=level_from_title(title),
        years_exp_min=years_from_text(text),
        skills=found,
    )
