"""One screening policy for enabled ATS boards."""

import re

from app.discovery.catalog import ALL_ROLES
from app.discovery.quality.compensation import normalize_compensation
from app.discovery.quality.location import normalize_location_and_eligibility
from app.skill_terms import mentions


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
    terms = categories or ALL_ROLES
    # A company overview can mention AI in every vacancy. Require title evidence.
    title = re.sub(r"[-_]+", " ", item.title.casefold())
    title = re.sub(r"\bai\s*(?:/|&|and)?\s*ml\b", "ai/ml", title)

    # Specific titles take precedence over general software, AI and quant aliases.
    def priority(key):
        if key in ("Software Development", "Artificial Intelligence", "Quantitative Finance"):
            return 3
        if key in (
            "Software Development Engineer (SDE)",
            "Software Engineer (SWE)",
            "Mobile App Development",
        ):
            return 2
        if key in (
            "SDET",
            "AI / ML Research",
            "Quant Development",
            "Quant Research",
            "Quant Trading",
            "React Native",
            "Android / Kotlin",
            "iOS / Swift",
        ):
            return 0
        return 1

    for category in sorted(terms, key=priority):
        if (
            category in ("Software Development Engineer (SDE)", "Software Engineer (SWE)")
            and "in test" in title
        ):
            continue
        keywords = terms[category]
        for text in dict.fromkeys((item.title.casefold(), title)):
            for term in keywords:
                term = term.casefold().strip()
                if not term:
                    continue
                suffix = (
                    ""
                    if term in ("data scien", "data analy", "data engineer", "ai engineer")
                    else r"(?!\w)"
                )
                if re.search(r"(?<!\w)" + re.escape(term) + suffix, text):
                    return category
    return None


def catalogue_role(item, skills, categories, excluded):
    """Use published tags and supporting text when the AICTE title is generic."""
    if not skills or re.search(
        r"(?i)\b(marketing|sales|recruitment|business development|customer support|human resources)\b",
        item.title,
    ):
        return None
    evidence = ", ".join(skills)
    if not re.search(r"[a-zA-Z]", item.title):
        return None
    tags = {v.casefold() for v in skills}
    if "javascript" in tags and tags.intersection({"html5", "css3", "responsive web design"}):
        evidence += ", web development"
    if {"javascript", "google apps script", "workflow automation"} <= tags:
        evidence += ", software development"
    tagged = item.model_copy(
        update={"title": evidence, "description": f"{item.title} {item.description or ''}"}
    )
    direct = role(tagged, categories, excluded)
    if direct:
        return direct
    # Require technical tags before considering the free-form job description.
    if not re.search(
        r"(?i)\b(html5?|css3?|sql|javascript|java|python|cuda|pytorch|tensorflow|llm|ml|ai|c\+\+|react|flutter|iot|robotics|software|computer science)\b",
        evidence,
    ):
        return None
    body = (item.description or "").split("Skills:")[0][:1800]
    return role(tagged.model_copy(update={"title": body}), categories, excluded)


AICTE_MIN_MONTHLY_INR = 5000


def is_aicte(item):
    return item.source_provider == "aicte" or (
        item.source_provider == "gmail" and item.source_key == "aicte-india.org"
    )


def meets_aicte_stipend(item, floor=0):
    return (
        item.currency == "INR"
        and item.stipend_period == "month"
        and (item.stipend_min or 0) >= max(AICTE_MIN_MONTHLY_INR, floor)
    )


def compensation(item, floor):
    if item.source_provider == "aicte":
        # Never replace the published lower bound with figures from ad copy.
        return meets_aicte_stipend(item, floor)
    comp = normalize_compensation(item.description)
    if comp.stipend_min is not None:
        item.stipend_min, item.stipend_max = comp.stipend_min, comp.stipend_max
        item.currency, item.stipend_period = comp.currency, comp.period
    if is_aicte(item):
        return meets_aicte_stipend(item, floor)
    if not floor:
        return True
    if item.currency != "INR" or item.stipend_period not in ("year", "month"):
        return False
    return (item.stipend_min or 0) >= floor * (12 if item.stipend_period == "year" else 1)


def preference_rejection(item, prefs):
    """Apply owner constraints after India eligibility. Empty lists do not narrow results."""
    from app.discovery.quality.location import CITY_ALIASES

    def terms(key):
        return [x.strip().casefold() for x in prefs.get(key, []) if x.strip()]

    def contains(keyword):
        return re.search(r"(?<!\w)" + re.escape(keyword) + r"(?!\w)", full)

    original = f"{item.title}\n{item.description or ''}"
    full = original.casefold()
    include = terms("keywords")
    if include and not any(map(contains, include)):
        return "keywords"
    if not all(mentions(original, skill) for skill in terms("required_skills")):
        return "required_skills"
    modes = terms("work_modes")
    if modes and item.work_mode not in modes and len(set(modes)) < 3:
        return "work_mode"
    if prefs.get("duration_months"):
        duration = re.fullmatch(r"(\d+)(?:-(\d+))? months?", item.internship_duration or "", re.I)
        if not duration or not any(
            int(duration[1]) <= n <= int(duration[2] or duration[1])
            for n in prefs["duration_months"]
        ):
            return "duration"
    locations = terms("locations")
    if locations and "india" not in locations:
        loc = normalize_location_and_eligibility(item.location, title=item.title)
        for place in locations:
            if place in ("remote", "remote (india)") and item.work_mode == "remote":
                break
            if CITY_ALIASES.get(place, (None,))[0] in loc.canonical_cities:
                break
            if re.search(
                r"(?<!\w)" + re.escape(place) + r"(?!\w)", (item.location or "").casefold()
            ):
                break
        else:
            return "location"
    return None
