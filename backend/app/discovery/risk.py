"""Local review indicators, never a claim that an employer is safe or fraudulent."""

import re
from urllib.parse import urlsplit

_RULES = [
    (
        r"\b(?:pay|submit|deposit|transfer|remit)\b.{0,40}\b(?:registration fee|training fee|joining fee|security deposit|refundable deposit|processing fee|application fee)\b|\b(?:registration|training|joining|application|processing) fee\s*(?:of |[:=-] *)?(?:₹|rs\.?|inr|\d)|\brefundable (?:security )?deposit\b",
        "Upfront payment or deposit requested. Do not pay to apply.",
    ),
    (
        r"\b(?:share|send|provide|submit|enter|disclose)\b.{0,45}\b(?:otp|password|upi pin|cvv|one.time password)\b",
        "A request for an authentication secret appears in the listing. Never share it.",
    ),
    (
        r"\b(?:send|share|submit|upload|provide)\b.{0,45}\b(?:aadhaar|aadhar|pan card|bank details|bank account|passport copy)\b",
        "Identity or banking details requested. Check the employer and the hiring stage first.",
    ),
    (
        r"\b(?:guaranteed (?:placement|selection|job offer)|100% (?:job |placement )?guarantee|no interview required)\b",
        "The listing promises selection or skips interviews. Verify the offer independently.",
    ),
    (
        r"\b(?:apply|contact|message|send|dm|interview)\b.{0,35}\b(?:whatsapp|telegram)\b",
        "Recruitment through a messaging app. Check the official careers page.",
    ),
]
_RULES = [(re.compile(pattern, re.I), message) for pattern, message in _RULES]
_NEGATION = re.compile(r"\b(?:never|no|do not|don't|will not|without|not required to)\b", re.I)


def warnings(title, description, listing_url, destination=None):
    findings = []
    sentences = re.split(r"[.!?;\n]+", f"{title}\n{description or ''}"[:100000])
    for pattern, message in _RULES:
        for line in sentences:
            match = pattern.search(line)
            if match and not _NEGATION.search(line[max(0, match.start() - 42) : match.start()]):
                findings.append(message)
                break
    hosts = []
    for url in (listing_url, destination):
        if not url:
            continue
        try:
            parsed = urlsplit(str(url))
            host = (parsed.hostname or "").lower().rstrip(".").removeprefix("www.")
            if not host or parsed.scheme != "https" or parsed.username or parsed.password:
                findings.append(
                    "This link lacks HTTPS or has an unusual address. Verify it before opening."
                )
            if host in {
                "bit.ly",
                "tinyurl.com",
                "t.co",
                "wa.me",
                "t.me",
                "forms.gle",
                "shorturl.at",
            }:
                findings.append(
                    "A shortened, messaging or hosted form link hides the employer destination."
                )
            hosts.append(host)
        except ValueError:
            findings.append("Malformed destination. Find the job on the official careers site.")
    if len(hosts) == 2 and hosts[0] != hosts[1]:
        findings.append("The draft destination uses a different host from the original listing.")
    return list(dict.fromkeys(findings))
