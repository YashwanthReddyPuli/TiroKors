"""Read only new, authenticated job alerts under one explicit Gmail label."""

import base64
import hashlib
import re
from datetime import UTC, datetime
from email.utils import getaddresses
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlencode, urlsplit
from uuid import uuid4

import httpx

from app.api.v1.core import Preferences
from app.communications.gmail.sync import GMAIL_API_BASE, GmailSyncAdapter
from app.communications.live import gateway
from app.core.database import get_session_factory
from app.discovery.normalizer import extract_skills, normalize_posting
from app.discovery.schemas import RawPosting
from app.discovery.store import merge_in_session
from app.models import MailConnection, Preference
from app.shortlist import eligible

LABEL = "TiroKors/Jobs"
ROOTS = ("linkedin.com", "indeed.com", "naukri.com", "internshala.com", "wellfound.com")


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
    }
    if root in patterns and re.fullmatch(patterns[root] + "/?", url.path):
        return "https://" + url.netloc + url.path
    return None


class Cards(HTMLParser):
    def __init__(self, root):
        super().__init__()
        self.root = root
        self.lines = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "head"):
            self.skip += 1
        if tag == "a" and not self.skip:
            link = job_url(dict(attrs).get("href") or "", self.root)
            self.lines.append(link or "---")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head"):
            self.skip = max(0, self.skip - 1)

    def handle_data(self, data):
        if not self.skip and data.strip():
            self.lines.append(" ".join(data.split()))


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
        current = None
        fields = []
        for line in parser.lines + ["---"]:
            if line == "---" or line.startswith("https://"):
                if current:
                    yield current, fields
                current = job_url(line, root)
                fields = []
            elif len(fields) < 4:
                fields.append(line)
    else:
        lines = []
        for line in body.splitlines():
            if line.strip().startswith("https://"):
                if link := job_url(line.strip(), root):
                    yield link, lines[-4:]
                lines = []
            elif line.strip():
                lines.append(line.strip())


def parse_alert(payload, prefs, now):
    root = sender(payload)
    if not root:
        return []
    found = {}
    for kind, body in parts(payload):
        for link, fields in cards(kind, body, root):
            if len(fields) < 3 or not all(
                re.fullmatch(r"[\w &+.,()/–#-]{1,120}", v) for v in fields[:3]
            ):
                continue
            title, company, location = fields[:3]
            skills = (
                extract_skills(fields[3])
                if len(fields) > 3 and fields[3].lower().startswith("skills:")
                else []
            )
            raw = RawPosting(
                external_id=hashlib.sha256(link.encode()).hexdigest(),
                title=title,
                company=company,
                location=location,
                description=", ".join(skills) or None,
                apply_url=link,
                source_url=link,
                source_provider="gmail",
                source_key=root,
                source_name="Gmail · " + root,
            )
            item = normalize_posting(raw, now)
            item.id = str(uuid4())
            if eligible(item, prefs, now) and (link not in found or skills):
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
    page = await get("/messages", **params)
    items = []
    for entry in page.get("messages", []):
        if not re.fullmatch("[a-zA-Z0-9_-]+", entry["id"]):
            continue
        msg = await get("/messages/" + entry["id"], format="full")
        if label not in msg.get("labelIds", []) or {"SPAM", "TRASH", "SENT", "DRAFT"}.intersection(
            msg["labelIds"]
        ):
            continue
        if after * 1000 < int(msg["internalDate"]) < before * 1000:
            items.extend(parse_alert(msg["payload"], prefs, now))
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
