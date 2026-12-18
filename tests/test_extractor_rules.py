import pytest

from jobmarket.extractor.rules import (
    classify_title,
    extract_rules,
    level_from_title,
    level_from_years,
    load_roles,
    load_skills,
    years_from_text,
)

ROLES = load_roles()
SKILLS = load_skills()


@pytest.mark.parametrize(
    "title, role",
    [
        ("Data Analyst", "data_analyst"),
        ("Senior Data Analyst - Marketing", "data_analyst"),
        ("Marketing Data Analyst", "data_analyst"),
        ("Analytics Engineer", "data_engineer"),
        ("ETL Developer", "data_engineer"),
        ("Applied Scientist", "data_scientist"),
        ("Senior Machine Learning Engineer", "ml_ai_engineer"),
        ("LLM Engineer", "ml_ai_engineer"),
        ("MLOps Engineer", "ml_ai_engineer"),
        ("Business Analyst", "business_analyst"),
        ("System Analyst (Core Banking)", "business_analyst"),
        ("Power BI Developer", "bi_developer"),
        ("Network Engineer", "network_engineer"),
        ("NOC Engineer", "network_engineer"),
        ("Cloud Security Engineer", "security_engineer"),
        ("SOC Analyst", "soc_analyst"),
        ("Penetration Tester", "soc_analyst"),
        ("Backend Developer (Golang)", "software_developer"),
        ("Senior Software Engineer, Payments", "software_developer"),
        ("iOS Engineer", "software_developer"),
        ("Site Reliability Engineer", "devops_cloud"),
        ("Platform Engineer", "devops_cloud"),
        ("QA Automation Engineer", "qa_tester"),
        ("Embedded Firmware Engineer", "iot_embedded"),
        ("IT Support Specialist", "other_tech"),
        ("UX/UI Designer", "other_tech"),
        ("SAP FICO Consultant", "other_tech"),
        ("Pre-Sales Engineer", "other_tech"),
    ],
)
def test_role_from_title(title, role):
    assert classify_title(title, ROLES) == (role, "matched")


@pytest.mark.parametrize(
    "title",
    [
        "Sales Manager",
        "Account Executive",
        "Data Center Technician",
        "Recruiter",
        "Customer Service Officer",
        "SOC Operations Supervisor",
        "Warehouse Supervisor",
    ],
)
def test_not_tech_titles(title):
    assert classify_title(title, ROLES) == ("not_tech", "not_tech")


def test_ambiguous_and_unmatched():
    assert classify_title("Data Specialist", ROLES) == (None, "ambiguous")
    assert classify_title("Store Manager", ROLES) == (None, "unmatched")


@pytest.mark.parametrize(
    "title, level",
    [
        ("Software Engineer Intern", "intern"),
        ("นักศึกษาฝึกงาน Data", "intern"),
        ("Junior Data Analyst", "entry"),
        ("Graduate Software Engineer", "entry"),
        ("Senior Backend Engineer", "senior"),
        ("Sr. Data Engineer", "senior"),
        ("Engineering Manager", "senior"),
        ("Software Engineer II", "mid"),
        ("Data Engineer", None),
    ],
)
def test_level_from_title(title, level):
    assert level_from_title(title) == level


def test_years_from_text():
    assert years_from_text("At least 3 years of experience with Python") == 3
    assert years_from_text("2-4 years experience in data") == 2
    assert years_from_text("5+ years of working experience; 10 years company history") == 5
    assert years_from_text("มีประสบการณ์ 1-3 ปี ด้าน SQL") == 1
    assert years_from_text("ประสบการณ์อย่างน้อย 2 ปี") == 2
    assert years_from_text("Founded 20 years ago") is None
    assert years_from_text("No experience required") is None


def test_level_from_years():
    assert [level_from_years(y) for y in (None, 0, 2, 3, 4, 5, 8)] == [
        None,
        "entry",
        "entry",
        "mid",
        "mid",
        "senior",
        "senior",
    ]


def find(text):
    return SKILLS.find(text)


def test_aliases_map_to_one_skill():
    # PRD 3: "Power BI", "PowerBI", "PBI" must not be counted separately
    for text in ("Power BI", "PowerBI reports", "PBI", "Microsoft Power BI"):
        assert find(text) == {"Power BI"}


def test_word_boundaries():
    assert find("We use Google Cloud") == {"GCP"}  # no "Go" inside "Google"
    assert "Go" in find("Backend in Go, Python and SQL")
    assert "Go" in find("Golang developer")
    assert "Go" not in find("Go live with the new system")
    assert "Java" not in find("JavaScript and TypeScript")
    assert {"JavaScript", "TypeScript"} <= find("JavaScript and TypeScript")
    assert "C++" in find("C/C++ and Python")
    assert "C" in find("C/C++ and Python")
    assert "C" not in find("Grade C or above, C-level stakeholders")
    assert "React" not in find("React Native")
    assert "React Native" in find("React Native")
    assert ".NET" in find("C# .NET Core")
    assert "C#" in find("C# .NET Core")


def test_r_language_only_in_lists():
    assert "R" in find("Python, R, SQL")
    assert "R" in find("Python or R")
    assert "R" not in find("R&D team")
    assert "R" not in find("Our HR team")


def test_thai_text_around_english_words():
    assert {"Python", "SQL"} <= find("มีความรู้Python และSQL")
    assert "English" in find("สามารถสื่อสารภาษาอังกฤษได้")
    assert "Thai" in find("Fluent in Thai and English")
    assert "Thai" not in find("Our Thai office in Bangkok")


def test_lookup_maps_llm_names():
    assert SKILLS.lookup("powerbi") == "Power BI"
    assert SKILLS.lookup("Amazon Web Services") == "AWS"
    assert SKILLS.lookup("Python 3") == "Python"
    assert SKILLS.lookup("Quantum Basket Weaving") is None


def test_extract_rules_not_tech_skips_skills_and_llm():
    r = extract_rules("Sales Executive", "Excel, English", ROLES, SKILLS)
    assert r.role_id == "not_tech" and r.skills == set() and not r.needs_llm


def test_extract_rules_tech_posting():
    r = extract_rules(
        "Junior Data Engineer",
        "Requirements: 1-2 years of experience. Python, SQL, Airflow, AWS. Good English.",
        ROLES,
        SKILLS,
    )
    assert r.role_id == "data_engineer"
    assert r.level == "entry"
    assert r.years_exp_min == 1
    assert {"Python", "SQL", "Airflow", "AWS", "English"} <= r.skills
    assert r.needs_llm


def test_dictionary_has_no_duplicate_names():
    seen = {}
    for s in SKILLS.skills:
        for w in [s.name, *s.aliases]:
            key = w.lower()
            assert key not in seen, f"{w!r} in both {seen.get(key)} and {s.name}"
            seen[key] = s.name
