"""One screening policy for enabled ATS boards."""

import re

from app.discovery.quality.compensation import normalize_compensation
from app.discovery.quality.location import normalize_location_and_eligibility
from app.discovery.quality.roles import CORE_ROLE_KEYWORDS


def locate(item):
    loc = normalize_location_and_eligibility(
        item.location,
        title=item.title,
        work_mode_hint=item.work_mode,
        is_remote_hint=item.work_mode == "remote",
    )
    item.eligibility_status = loc.eligibility_status
    item.eligibility_reason = loc.eligibility_reason
    item.country_code = loc.country_code
    if loc.work_mode != "unknown":
        item.work_mode = loc.work_mode


def role(item, categories, excluded):
    full = f"{item.title}\n{item.description or ''}".casefold()
    if any(x.casefold() in full for x in excluded or [] if x.strip()):
        return None
    terms = categories or CORE_ROLE_KEYWORDS
    # A company overview can mention AI in every vacancy. Require title evidence.
    title = re.sub(r"[-_]+", " ", item.title.casefold())
    title = re.sub(r"\bai\s*(?:/|&|and)?\s*ml\b", "ai/ml", title)
    for text in dict.fromkeys((item.title.casefold(), title)):
        for category, keywords in terms.items():
            for term in keywords:
                term = term.casefold().strip()
                if not term or term == "agents":
                    continue
                suffix = (
                    ""
                    if term in ("data scien", "data analy", "data engineer", "ai engineer")
                    else r"(?!\w)"
                )
                if re.search(r"(?<!\w)" + re.escape(term) + suffix, text):
                    return category
    return None


def compensation(item, floor):
    comp = normalize_compensation(item.description)
    if comp.stipend_min is not None:
        item.stipend_min, item.stipend_max = comp.stipend_min, comp.stipend_max
        item.currency, item.stipend_period = comp.currency, comp.period
    if not floor:
        return True
    if item.currency != "INR" or item.stipend_period not in ("year", "month"):
        return False
    return (item.stipend_max or item.stipend_min or 0) >= floor * (
        12 if item.stipend_period == "year" else 1
    )
