"""Connectors: one module per source. Each has fetch(token, client) -> raw items
and parse(item, company_name) -> JobPosting, so parsing is testable offline."""

from types import ModuleType

from jobmarket.connectors import ashby, greenhouse, jobs2web, lever, smartrecruiters, workable
from jobmarket.connectors.careers import kasikorn, lmwn, pttdigital, shopee

ATS: dict[str, ModuleType] = {
    "greenhouse": greenhouse,
    "lever": lever,
    "ashby": ashby,
    "smartrecruiters": smartrecruiters,
    "workable_search": workable,
    "jobs2web": jobs2web,  # board_token = careers-site host
}
CAREERS_PAGES: dict[str, ModuleType] = {
    "kasikorn": kasikorn,
    "lmwn": lmwn,
    "pttdigital": pttdigital,
    "shopee": shopee,
}


def get_connector(source_system: str, board_token: str | None) -> ModuleType:
    if source_system == "careers_page":
        return CAREERS_PAGES[board_token or ""]
    return ATS[source_system]
