"""Read-only verification of candidate public boards. Never persist or enable them."""

import asyncio
import json

from app.discovery.service import DiscoveryService, normalize_posting, screen
from app.discovery.quality.internship import evaluate_internship_eligibility

CANDIDATES = {
    "ashby": [
        "certifyos",
        "prosus",
        "sprinto-careers",
        "plivo",
        "atlan",
        "relevanceai",
        "glean",
        "elevenlabsindia",
    ],
    "lever": [
        "weekdayworks",
        "paytmpayments",
        "sliceit",
        "porter",
        "unacademy",
        "pattern",
        "aera",
        "zeta",
        "tekion",
        "velotio",
    ],
    "greenhouse": [
        "phonepeindia",
        "gleanwork",
        "razorpaysoftwareprivatelimited",
        "hackerrank",
        "cleartax",
        "postman",
        "whatfix",
        "6sense",
        "sprinklrinc",
        "miro",
        "gravitonresearchcapital",
        "towerresearchcapital",
    ],
}


async def audit():
    service = DiscoveryService(use_db=False)
    for provider, keys in CANDIDATES.items():
        for key in keys:
            await asyncio.sleep(1)
            try:
                rows = await service._connectors[provider].fetch_postings(key, key)
                india, matches = 0, []
                for raw in rows:
                    item = normalize_posting(raw)
                    screen.locate(item)
                    if item.eligibility_status != "eligible":
                        continue
                    india += 1
                    if (
                        screen.role(item, None, [])
                        and evaluate_internship_eligibility(
                            raw.title,
                            employment_type=raw.employment_type,
                            description=raw.description,
                            deadline=raw.deadline,
                        ).is_internship
                    ):
                        matches.append(item.title[:100])
                print("BOARD", provider, key, len(rows), india, json.dumps(matches[:8]), flush=True)
            except Exception as error:
                print("UNVERIFIED", provider, key, type(error).__name__, flush=True)


if __name__ == "__main__":
    asyncio.run(audit())
