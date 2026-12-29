"""Location normalization, Indian city/state aliases, and strict India eligibility."""

from __future__ import annotations

import re

from pydantic import BaseModel

from app.discovery.normalizer import classify_work_mode
from app.discovery.schemas import EligibilityStatus, WorkMode

CITY_ALIASES: dict[str, tuple[str, str]] = {
    "bangalore": ("Bengaluru", "Karnataka"),
    "bengaluru": ("Bengaluru", "Karnataka"),
    "gurugram": ("Gurugram", "Haryana"),
    "gurgaon": ("Gurugram", "Haryana"),
    "bombay": ("Mumbai", "Maharashtra"),
    "mumbai": ("Mumbai", "Maharashtra"),
    "madras": ("Chennai", "Tamil Nadu"),
    "chennai": ("Chennai", "Tamil Nadu"),
    "calcutta": ("Kolkata", "West Bengal"),
    "kolkata": ("Kolkata", "West Bengal"),
    "trivandrum": ("Thiruvananthapuram", "Kerala"),
    "thiruvananthapuram": ("Thiruvananthapuram", "Kerala"),
    "hyderabad": ("Hyderabad", "Telangana"),
    "pune": ("Pune", "Maharashtra"),
    "delhi": ("Delhi", "Delhi"),
    "new delhi": ("New Delhi", "Delhi"),
    "ncr": ("Delhi NCR", "Delhi NCR"),
    "noida": ("Noida", "Uttar Pradesh"),
    "ahmedabad": ("Ahmedabad", "Gujarat"),
    "kochi": ("Kochi", "Kerala"),
    "jaipur": ("Jaipur", "Rajasthan"),
    "indore": ("Indore", "Madhya Pradesh"),
    "chandigarh": ("Chandigarh", "Chandigarh"),
    "mysore": ("Mysuru", "Karnataka"),
    "mysuru": ("Mysuru", "Karnataka"),
    "mangalore": ("Mangaluru", "Karnataka"),
    "mangaluru": ("Mangaluru", "Karnataka"),
    "manipal": ("Manipal", "Karnataka"),
    "hubballi": ("Hubballi", "Karnataka"),
    "visakhapatnam": ("Visakhapatnam", "Andhra Pradesh"),
    "vizag": ("Visakhapatnam", "Andhra Pradesh"),
    "vijayawada": ("Vijayawada", "Andhra Pradesh"),
    "bhubaneswar": ("Bhubaneswar", "Odisha"),
    "mohali": ("Mohali", "Punjab"),
    "lucknow": ("Lucknow", "Uttar Pradesh"),
    "ghaziabad": ("Ghaziabad", "Uttar Pradesh"),
    "faridabad": ("Faridabad", "Haryana"),
    "nagpur": ("Nagpur", "Maharashtra"),
    "thane": ("Thane", "Maharashtra"),
    "surat": ("Surat", "Gujarat"),
    "vadodara": ("Vadodara", "Gujarat"),
    "gandhinagar": ("Gandhinagar", "Gujarat"),
    "bhopal": ("Bhopal", "Madhya Pradesh"),
    "guwahati": ("Guwahati", "Assam"),
    "patna": ("Patna", "Bihar"),
    "dehradun": ("Dehradun", "Uttarakhand"),
    "kozhikode": ("Kozhikode", "Kerala"),
    "coimbatore": ("Coimbatore", "Tamil Nadu"),
}

_INDIA_STATES_RE = re.compile(
    r"(?i)\b(karnataka|maharashtra|telangana|tamil\s+nadu|haryana|uttar\s+pradesh|west\s+bengal|gujarat|kerala|rajasthan|andhra\s+pradesh|odisha|madhya\s+pradesh|uttarakhand|assam|bihar|goa|chhattisgarh|jharkhand|himachal\s+pradesh|jammu\s+(?:and|&)\s+kashmir)\b"
)
_INDIA_TEXT_RE = re.compile(
    r"(?i)\b(india|anywhere\s+in\s+india|remote\s*[-–(/]?\s*india|india\s*[-–)/]?\s*remote)\b"
)
# Case-sensitive standalone ISO-2 'IN' or ISO-3 'IND' to avoid matching lowercase 'in'.
_INDIA_CODE_RE = re.compile(r"^(?:IN|IND)$|^(?i:remote|hybrid|onsite)\s*[-,( /]\s*(?:IN|IND)\)?$")

_NON_INDIA_RE = re.compile(
    r"(?i)\b("
    r"united\s+states|u\.s\.a?\.?|usa|uk|united\s+kingdom|canada|germany|france|"
    r"us|pakistan|sindh|philippines|manila|bangladesh|indonesia|malaysia|uae|dubai|"
    r"singapore|australia|netherlands|ireland|switzerland|japan|brazil|mexico|"
    r"qatar|doha|south\s+korea|seoul|romania|bucharest|dublin|honolulu|denver|"
    r"portugal|lisbon|lisboa|porto|coimbra|braga|"
    r"denmark|serbia|poland|spain|italy|sweden|norway|finland|"
    r"san\s+francisco|new\s+york|seattle|austin|boston|london|berlin|paris|toronto|"
    r"belgrade|aarhus|amsterdam|washington|detroit|huntsville|vancouver|bellevue|"
    r"emea|north\s+america|latam|europe\s+only|us\s+only|uk\s+only|eu\s+only"
    r")\b"
)
# Case-sensitive US state codes (e.g. ', CA', ', DC', ', MI', ', AL', ', NY', ', WA', ', TX')
_US_STATE_CODE_RE = re.compile(r",\s*(?:CA|DC|MI|AL|NY|WA|TX|MA|IL|GA|NC|VA|CO|HI)\b")
_BROAD_ELIGIBLE_RE = re.compile(r"(?i)\b(apac|asia[\s-]pacific|global|worldwide)\b")


class NormalizedLocation(BaseModel):
    raw_location: str | None = None
    canonical_cities: list[str] = []
    states: list[str] = []
    country_code: str | None = None
    work_mode: WorkMode = "unknown"
    eligibility_status: EligibilityStatus = "needs_review"
    eligibility_reason: str


def normalize_location_and_eligibility(
    location: str | None,
    *,
    title: str = "",
    work_mode_hint: str | None = None,
    is_remote_hint: bool | None = None,
) -> NormalizedLocation:
    raw = (location or "").strip() or None
    combined = f"{raw or ''}\n{title}".strip()
    combined_lower = combined.lower()

    work_mode = classify_work_mode(work_mode_hint, is_remote_hint, raw, title)

    cities: list[str] = []
    states: list[str] = []
    for alias, (canon_city, state) in CITY_ALIASES.items():
        if re.search(rf"(?i)\b{re.escape(alias)}\b", combined_lower):
            if canon_city not in cities:
                cities.append(canon_city)
            if state not in states:
                states.append(state)

    for st_match in _INDIA_STATES_RE.finditer(combined):
        st_name = st_match.group(1).title()
        if st_name not in states:
            states.append(st_name)

    ambiguous_in = bool(
        re.search(
            r"(?i)\b(indianapolis|indiana|fort wayne|bloomington|south bend|united states|usa)\b",
            raw or "",
        )
    )
    has_india = bool(
        cities
        or states
        or _INDIA_TEXT_RE.search(combined)
        or (not ambiguous_in and _INDIA_CODE_RE.search(raw or ""))
    )
    has_non_india = bool(_NON_INDIA_RE.search(raw or "") or _US_STATE_CODE_RE.search(raw or ""))

    if re.search(
        r"(?i)\b(?:(?:except|excluding|outside|not (?:available |open )?in)\s+(?:of\s+)?india"
        r"|india\s*(?:[-:–]\s*)?(?:is\s+)?(?:excluded|not (?:eligible|supported|allowed)))\b",
        combined,
    ):
        return NormalizedLocation(
            raw_location=raw, work_mode=work_mode, eligibility_status="ineligible",
            eligibility_reason="India explicitly excluded.",
        )
    if has_india and has_non_india and not _INDIA_TEXT_RE.search(raw or ""):
        return NormalizedLocation(
            raw_location=raw, work_mode=work_mode, eligibility_status="needs_review",
            eligibility_reason="Conflicting country signals.",
        )
    if has_india:
        return NormalizedLocation(
            raw_location=raw,
            canonical_cities=cities,
            states=states,
            country_code="IN",
            work_mode=work_mode,
            eligibility_status="eligible",
            eligibility_reason=f"Explicit India location/code matched ({raw or title}).",
        )

    if has_non_india:
        if _BROAD_ELIGIBLE_RE.search(raw or "") and work_mode == "remote":
            return NormalizedLocation(
                raw_location=raw,
                work_mode=work_mode,
                eligibility_status="needs_review",
                eligibility_reason=f"Broad region listed alongside non-India location ({raw}); requires review.",
            )
        return NormalizedLocation(
            raw_location=raw,
            work_mode=work_mode,
            eligibility_status="ineligible",
            eligibility_reason=f"Location targets outside India ({raw}).",
        )

    if work_mode == "remote":
        if re.search(r"(?i)\bworldwide\b", raw or ""):
            return NormalizedLocation(
                raw_location=raw,
                work_mode=work_mode,
                eligibility_status="eligible",
                eligibility_reason=f"Remote role explicitly open to {raw}.",
            )
        return NormalizedLocation(
            raw_location=raw,
            work_mode=work_mode,
            eligibility_status="needs_review",
            eligibility_reason="Ambiguous remote listing without explicit India eligibility.",
        )

    return NormalizedLocation(
        raw_location=raw,
        work_mode=work_mode,
        eligibility_status="needs_review",
        eligibility_reason=(
            "Location not specified by source." if not raw else f"Unrecognized location '{raw}'."
        ),
    )
