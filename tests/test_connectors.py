from jobmarket.connectors import ashby, get_connector, greenhouse, lever, smartrecruiters, workable
from jobmarket.connectors.careers import kasikorn, lmwn, pttdigital, shopee
from jobmarket.models import JobPosting


def check_common(p: JobPosting, system: str):
    assert p.source_system == system
    assert p.source_job_id and isinstance(p.source_job_id, str)
    assert p.title and p.title == p.title.strip()
    assert p.company_name
    assert p.raw


def test_greenhouse(load):
    items = load("greenhouse_sertis.json")["jobs"]
    p = greenhouse.parse(items[0], "Sertis")
    check_common(p, "greenhouse")
    assert p.source_job_id == str(items[0]["id"])
    assert "&lt;" not in p.description_html  # unescaped once
    assert p.posted_at


def test_lever_lists_all_locations(load):
    p = lever.parse(load("lever_portcast.json")[0], "Portcast")
    check_common(p, "lever")
    assert "Bangkok" in p.location
    assert p.posted_at and p.posted_at.startswith("20")
    assert p.salary_text is None


def test_ashby(load):
    p = ashby.parse(load("ashby_nivoda.json")["jobs"][0], "Nivoda")
    check_common(p, "ashby")
    assert "United States" in p.location
    assert p.salary_text is None  # no compensation summary -> NULL, never guessed


def test_smartrecruiters(load):
    p = smartrecruiters.parse(load("smartrecruiters_keenfinity.json")["content"][0], "Keenfinity")
    check_common(p, "smartrecruiters")
    assert "Bangkok" in p.location
    assert p.url.startswith("https://jobs.smartrecruiters.com/")


def test_workable_takes_company_from_item(load):
    p = workable.parse(load("workable_search.json")["jobs"][0])
    check_common(p, "workable_search")
    assert p.company_name == "CXG"
    assert p.location == "Thailand"
    assert p.is_remote  # TELECOMMUTE


def test_kasikorn_listing(load):
    items, total = kasikorn.parse_listing(load("careers_kasikorn.html"))
    assert items and total >= len(items)
    p = kasikorn.parse(items[0], "Kasikorn / KBTG")
    check_common(p, "careers_page")
    assert p.source_job_id.isdigit()
    assert p.location.endswith("Thailand")


def test_lmwn(load):
    p = lmwn.parse(load("careers_lmwn.json")[0], "LINE MAN Wongnai")
    check_common(p, "careers_page")
    assert p.url.startswith("https://careers.lmwn.com/")


def test_lmwn_korea_not_thailand():
    item = {"id": 1, "title": "Engineer", "locations": ["Pangyo"], "salary": "-"}
    p = lmwn.parse(item, "LINE MAN Wongnai")
    assert "Thailand" not in p.location
    assert p.salary_text is None


def test_shopee(load):
    p = shopee.parse(load("careers_shopee.json")["data"]["job_list"][0], "Shopee (Sea)")
    check_common(p, "careers_page")
    assert p.location == "Bangkok | Thailand"
    assert p.seniority_hint in shopee.LEVELS.values()


def test_pttdigital_has_no_staff_name(load):
    item = load("careers_pttdigital.json")["data"][0]
    assert "update_by" not in item
    p = pttdigital.parse(item, "PTT Digital")
    check_common(p, "careers_page")
    assert "  " not in p.title


def test_registry():
    assert get_connector("greenhouse", "agoda") is greenhouse
    assert get_connector("careers_page", "shopee") is shopee
