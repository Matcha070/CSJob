from jobmarket.connectors import (
    ashby,
    get_connector,
    greenhouse,
    jobs2web,
    lever,
    smartrecruiters,
    workable,
)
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


def test_smartrecruiters_detail_sections(load):
    item = load("smartrecruiters_keenfinity.json")["content"][0] | load(
        "smartrecruiters_detail.json"
    )
    p = smartrecruiters.parse(item, "Keenfinity")
    assert "<h3>" in p.description_html and len(p.description_html) > 500
    company = item["jobAd"]["sections"]["companyDescription"]["text"]
    assert company not in p.description_html  # boilerplate left out


def test_smartrecruiters_without_detail_is_empty(load):
    p = smartrecruiters.parse(load("smartrecruiters_keenfinity.json")["content"][0], "Keenfinity")
    assert p.description_html == ""


def test_kasikorn_job_description(load):
    desc = kasikorn.parse_description(load("careers_kasikorn_job.html"))
    assert "Company Overview" in desc
    assert "Apply now" not in desc  # stops at the matching </span>
    assert kasikorn.parse_description("<html>no description</html>") == ""


def test_lmwn_description(load):
    item = load("careers_lmwn.json")[0] | {
        "description": load("careers_lmwn_detail.json")["description"]
    }
    p = lmwn.parse(item, "LINE MAN Wongnai")
    assert "LINE MAN Wongnai" in p.description_html


def test_lmwn_fetch_joins_intro_and_content(load):
    detail = load("careers_lmwn_detail.json")

    class FakeClient:
        def get_json(self, url, params=None):
            return [{"id": 1104}] if url == lmwn.API else detail

    items = lmwn.fetch("", FakeClient())
    assert "About LINE MAN Wongnai" in items[0]["description"]
    assert "Build data pipelines" in items[0]["description"]  # the job body


def test_jobs2web_generic_site(load):
    items, _ = jobs2web.parse_listing(load("careers_kasikorn.html"))
    item = dict(items[0], base="https://careers.example.co.th")
    p = jobs2web.parse(item, "Example Group")
    check_common(p, "jobs2web")
    assert p.source_job_id.isdigit()
    assert p.url.startswith("https://careers.example.co.th/job/")
    assert p.location == items[0]["location"]  # not forced to Thailand
    assert get_connector("jobs2web", "careers.example.co.th") is jobs2web


def test_jobs2web_fetch_pages_and_details(load):
    listing = load("careers_kasikorn.html")
    job = load("careers_kasikorn_job.html")
    calls = []

    class FakeClient:
        def get_text(self, url, params=None):
            calls.append((url, params))
            if url.endswith("/search/"):
                return listing if params["startrow"] == 0 else ""
            return job

    items = jobs2web.fetch("careers.example.co.th", FakeClient())
    assert items and all(it["base"] == "https://careers.example.co.th" for it in items)
    assert all("Company Overview" in it["description"] for it in items)
    assert calls[0] == ("https://careers.example.co.th/search/", {"q": "", "startrow": 0})


def test_jobs2web_location_defaults_to_thailand():
    assert jobs2web.thai_location("") == "Thailand"
    assert jobs2web.thai_location("10500") == "10500 | Thailand"
    assert jobs2web.thai_location("TH, 10260") == "TH, 10260 | Thailand"
    assert jobs2web.thai_location("Bangkok, TH") == "Bangkok, TH"
    assert jobs2web.thai_location("Ho Chi Minh, VN") == "Ho Chi Minh, VN"  # left to the filter


def test_jobs2web_unescapes_paths():
    row = (
        '<tr class="data-row"><a class="jobTitle-link" '
        'href="/job/F&amp;A-IT-Support-10500/534235901/">F&amp;A IT Support</a></tr>'
    )
    items, total = jobs2web.parse_listing(row)
    assert items[0]["path"] == "/job/F&A-IT-Support-10500/534235901/"
    assert items[0]["title"] == "F&A IT Support" and total == 1
