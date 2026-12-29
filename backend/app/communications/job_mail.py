"""Read only new, authenticated job alerts under one explicit Gmail label."""

import base64
import hashlib
import re
from datetime import UTC, datetime, time
from email.utils import getaddresses
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlencode, urlsplit
from uuid import uuid4
from zoneinfo import ZoneInfo

import httpx

from app.api.v1.core import Preferences
from app.communications.gmail.sync import GMAIL_API_BASE, GmailSyncAdapter
from app.communications.live import gateway
from app.core.database import get_session_factory
from app.discovery.academic import AcademicRequirements
from app.discovery.normalizer import extract_skills, normalize_posting
from app.discovery.schemas import RawPosting
from app.discovery.store import merge_in_session
from app.models import MailConnection, Preference
from app.shortlist import eligible

LABEL = "TiroKors/Jobs"
ROOTS = (
    "linkedin.com",
    "indeed.com",
    "naukri.com",
    "internshala.com",
    "wellfound.com",
    "foundit.in",
    "cutshort.io",
    "hirist.tech",
    "unstop.com",
    "aicte-india.org",
)


def sender(payload):
    headers = payload.get("headers", [])

    def values(key):
        return [h["value"] for h in headers if h["name"].lower() == key]

    addresses = getaddresses(values("from"))
    results = values("authentication-results")
    if len(addresses) != 1 or not results:
        return None
    domain = addresses[0][1].lower().partition("@")[2]
    auth = results[0].lower().strip()
    if not auth.startswith("mx.google.com;") or not re.search(
        r"(?:^|;)\s*dmarc=pass\b[^;]*\bheader\.from=" + re.escape(domain) + r"(?=[;\s]|$)", auth
    ):
        return None
    return next((x for x in ROOTS if domain == x or domain.endswith("." + x)), None)


def job_url(raw, root):
    try:
        url = urlsplit(raw)
    except ValueError:
        return None
    if root == "aicte-india.org":
        if url.scheme != "https" or url.netloc != "internship.aicte-india.org":
            return None
        if re.fullmatch(r"/internships/1-INTERNSHIP(?:GOV)?_[a-zA-Z0-9]{8,100}/?", url.path):
            return "https://internship.aicte-india.org" + url.path.rstrip("/")
        if url.path == "/internship-details.php":
            uid = parse_qs(url.query).get("uid", [""])[0]
            if re.fullmatch(r"[a-zA-Z0-9+/=]{8,180}", uid):
                return "https://internship.aicte-india.org/internship-details.php?" + urlencode(
                    {"uid": uid}
                )
        return None
    if url.scheme != "https" or url.netloc not in {root, "www." + root, "in." + root}:
        return None
    if root == "linkedin.com":
        match = re.fullmatch(r"/(?:comm/)?jobs/view/(?:[\w-]+-)?(\d{5,20})/?", url.path)
        return "https://www.linkedin.com/jobs/view/" + match[1] if match else None
    if root == "indeed.com" and url.path == "/viewjob":
        key = parse_qs(url.query).get("jk", [""])[0]
        if re.fullmatch("[a-fA-F0-9]{8,32}", key):
            return "https://in.indeed.com/viewjob?jk=" + key
    patterns = {
        "naukri.com": r"/job-listings-[\w-]+-\d+",
        "internshala.com": r"/internship/detail/[\w-]+",
        "wellfound.com": r"/jobs/\d+[\w-]*",
        "foundit.in": r"/job/(?:[\w-]+-)?\d{5,15}",
        "cutshort.io": r"/job/[a-zA-Z0-9_-]{6,180}",
        "hirist.tech": r"/j/[\w-]+-\d{5,15}",
        "unstop.com": r"/internships/[\w-]+-\d{5,15}",
    }
    if len(url.path) <= 300 and root in patterns and re.fullmatch(patterns[root] + "/?", url.path):
        return "https://" + url.netloc + url.path
    return None


class Cards(HTMLParser):
    def __init__(self, root):
        super().__init__()
        self.root = root
        self.lines = []
        self.skip = 0
        self.anchor = None

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "head"):
            self.skip += 1
        if tag == "a" and not self.skip:
            link = job_url(dict(attrs).get("href") or "", self.root)
            self.lines.append(link or "---")
            self.anchor = [] if link else None

    def handle_endtag(self, tag):
        if tag == "a" and self.anchor is not None:
            if self.anchor:
                self.lines.append(" ".join(self.anchor))
            self.anchor = None
        if tag in ("script", "style", "head"):
            self.skip = max(0, self.skip - 1)

    def handle_data(self, data):
        if not self.skip and data.strip() and not data.strip().startswith(("http://", "https://")):
            target = self.anchor if self.anchor is not None else self.lines
            target.append(" ".join(data.split()))


def parts(node, depth=0):
    if depth > 6 or node.get("filename"):
        return
    kind = node.get("mimeType", "")
    if kind.startswith("multipart/"):
        for part in node.get("parts", [])[:12]:
            yield from parts(part, depth + 1)
    data = node.get("body", {}).get("data", "")
    if kind in ("text/plain", "text/html") and 0 < len(data) <= 400000:
        try:
            yield kind, base64.urlsafe_b64decode(data + "===").decode()
        except ValueError:
            return


def cards(kind, body, root):
    if kind == "text/html":
        parser = Cards(root)
        parser.feed(body)
        parser.close()
        current = None
        fields = []
        for line in parser.lines + ["---"]:
            if line == "---" or line.startswith("https://"):
                if current:
                    yield current, fields
                current = job_url(line, root)
                fields = []
            elif len(fields) < 7:
                fields.append(line)
    else:
        lines = []
        for line in body.splitlines():
            line = line.strip()
            url = re.fullmatch(
                r"(?:(?:apply(?: now)?|view (?:job|internship)|job link|url)\s*:?\s*)?<?(https://[^\s<>]+)>?",
                line,
                re.I,
            )
            if url:
                if link := job_url(url[1], root):
                    yield link, lines[-7:]
                lines = []
            elif line:
                lines.append(line)


def listing_fields(fields):
    """Accept bounded job cards, omitting preambles and unrelated footer text."""
    start = next(
        (i for i, line in enumerate(fields) if re.search(r"(?i)\bintern(?:ship)?\b", line)), None
    )
    if start is None:
        return None
    title, *rest = fields[start:]
    title = re.sub(r"(?i)^(?:role|title|job title):\s*", "", title)
    pieces = re.split(r"(?i)\s+at\s+", title, maxsplit=1)
    if len(pieces) == 2:
        title, employer = pieces
        rest.insert(0, employer)
    if not rest:
        return None
    employer = re.sub(r"(?i)^company:\s*", "", rest.pop(0))
    split = re.split(r"\s+[·•|]\s+", employer, maxsplit=1)
    if len(split) == 2:
        employer, location = split
    elif rest:
        location = re.sub(r"(?i)^location:\s*", "", rest.pop(0))
    else:
        return None
    values = [v.strip() for v in (title, employer, location)]
    if not all(re.fullmatch(r"[\w &+.,()/–#-]{1,120}", v) for v in values):
        return None
    description = []
    mode = None
    for field in rest[:4]:
        if re.match(r"(?i)^(?:required |preferred )?skills:", field):
            skills = extract_skills(field)
            if skills:
                prefix = (
                    "Required skills: " if field.lower().startswith("required ") else "Skills: "
                )
                description.append(prefix + ", ".join(skills))
        elif match := re.fullmatch(
            r"(?i)(?:work mode:\s*)?(remote|online|hybrid|on[- ]?site)", field
        ):
            mode = {"online": "remote", "on-site": "onsite", "on site": "onsite"}.get(
                match[1].lower(), match[1].lower()
            )
        elif match := re.fullmatch(
            r"(?i)stipend:\s*((?:₹|INR)\s*[0-9,]{1,10}k?\s*(?:/|per )\s*(?:month|year|week))", field
        ):
            description.append("Stipend: " + match[1])
    return *values, "\n".join(description) or None, mode


def aicte_metadata(fields):
    """Recognize explicit labels only in authenticated email cards; no link fetching."""
    deadline = None
    host = "unknown"
    data = {}
    evidence = []
    for line in fields:
        if m := re.fullmatch(r"(?i)(?:apply by|deadline):\s*(\d{4}-\d{2}-\d{2})", line):
            try:
                deadline = datetime.combine(
                    datetime.strptime(m[1], "%Y-%m-%d").date(),
                    time.max,
                    ZoneInfo("Asia/Kolkata"),
                ).astimezone(UTC)
            except ValueError:
                pass
        if m := re.fullmatch(
            r"(?i)host type:\s*(government|public sector|academic|private|nonprofit)", line
        ):
            host = m[1].lower().replace(" ", "_")
        if m := re.fullmatch(r"(?i)(degree|branch):\s*([\w .,/&-]{1,150})", line):
            if m[2].casefold() not in {"any", "all"}:
                data["degrees" if m[1].lower() == "degree" else "branches"] = [
                    part.strip() for part in m[2].split(",") if part.strip()
                ]
                evidence.append(line)
        if m := re.fullmatch(r"(?i)graduation year:\s*(20\d{2})", line):
            data["graduation_years"] = [int(m[1])]
            evidence.append(line)
    return (
        deadline,
        host,
        AcademicRequirements(evidence="\n".join(evidence), **data) if data else None,
    )


def parse_alert(payload, prefs, now):
    root = sender(payload)
    if not root:
        return []
    found = {}
    for kind, body in parts(payload):
        for link, fields in cards(kind, body, root):
            parsed = listing_fields(fields)
            if not parsed:
                continue
            title, company, location, description, mode = parsed
            deadline, host, criteria = (
                aicte_metadata(fields) if root == "aicte-india.org" else (None, "unknown", None)
            )
            raw = RawPosting(
                external_id=hashlib.sha256(link.encode()).hexdigest(),
                title=title,
                company=company,
                location=location,
                description=description,
                work_mode_hint=mode,
                deadline=deadline,
                host_type=host,
                academic_requirements=criteria,
                apply_url=link,
                source_url=link,
                source_provider="gmail",
                source_key=root,
                source_name="Gmail · " + root,
            )
            item = normalize_posting(raw, now)
            item.id = str(uuid4())
            if eligible(item, prefs, now) and (
                link not in found or len(item.required_skills) > len(found[link].required_skills)
            ):
                found[link] = item
    return list(found.values())


async def read_page(client, adapter, headers, cursor, prefs, now):
    async def get(path, **params):
        url = GMAIL_API_BASE + path + "?" + urlencode(params)
        response = await adapter._get_json(client, url, headers)
        response.raise_for_status()
        return response.json()

    labels = await get("/labels")
    label = next(entry["id"] for entry in labels["labels"] if entry["name"] == LABEL)
    before = cursor.get("before", int(now.timestamp()) - 60)
    after = cursor["after"]
    if before <= after:
        return [], cursor
    params = {"labelIds": label, "q": f"after:{after} before:{before}", "maxResults": 20}
    if cursor.get("page"):
        params["pageToken"] = cursor["page"]
    try:
        page = await get("/messages", **params)
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code != 400 or "pageToken" not in params:
            raise
        # Resume the same fixed interval from its first page. Imports are idempotent.
        del params["pageToken"]
        page = await get("/messages", **params)
    items = []
    for entry in page.get("messages", []):
        if not re.fullmatch("[a-zA-Z0-9_-]+", entry["id"]):
            continue
        try:
            msg = await get("/messages/" + entry["id"], format="full")
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                continue
            raise
        if label not in msg.get("labelIds", []) or {"SPAM", "TRASH", "SENT", "DRAFT"}.intersection(
            msg["labelIds"]
        ):
            continue
        if after * 1000 < int(msg["internalDate"]) < before * 1000:
            try:
                items.extend(parse_alert(msg.get("payload", {}), prefs, now))
            except (ValueError, AssertionError, UnicodeError):
                # Isolate malformed MIME and HTML without logging private content.
                continue
    token = page.get("nextPageToken")
    return items, (
        {"after": after, "before": before, "page": token} if token else {"after": before - 1}
    )


async def sync_jobs():
    now = datetime.now(UTC)
    with get_session_factory().begin() as db:
        owner = db.get(Preference, 1)
        if not owner or not owner.settings.get("gmail_jobs"):
            return
        prefs = Preferences.model_validate(owner.settings)
        row = db.get(MailConnection, 1, with_for_update=True)
        if not row:
            return
        cursor = row.jobs_cursor
        if not cursor:
            row.jobs_cursor = {"after": int(now.timestamp())}
            return
    auth = gateway()
    adapter = GmailSyncAdapter(oauth=auth, store=auth.store)
    headers = await adapter._auth_headers("owner")
    async with httpx.AsyncClient(timeout=10, trust_env=False) as client:
        items, next_cursor = await read_page(client, adapter, headers, cursor, prefs, now)
    with get_session_factory().begin() as db:
        owner = db.get(Preference, 1, with_for_update=True)
        row = db.get(MailConnection, 1, with_for_update=True)
        if (
            not owner
            or Preferences.model_validate(owner.settings) != prefs
            or not row
            or row.jobs_cursor != cursor
            or row.encrypted != auth.store.loaded
        ):
            return
        if items:
            merge_in_session(db, items)
        row.jobs_cursor = next_cursor
