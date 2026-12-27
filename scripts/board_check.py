"""Read-only verification of candidate public boards. Never persist or enable them."""

import asyncio
import json

from app.discovery.catalog import CS_ROLES, categories_for
from app.discovery.quality.internship import evaluate_internship_eligibility
from app.discovery.service import DiscoveryService, normalize_posting, screen

CANDIDATES = {
    "ashby": ["Meraki-Labs", "interview-kickstart", "bolna", "span", "evaratus"],
    "lever": ["drivetrain", "Wayground", "shyftlabs", "rosaiclabs"],
    "greenhouse": [
        "singlestore", "formaaiinc3", "cloudsek", "greenlandinvestmentmanagement",
        "zyngaearlycareers", "arcesiumllc", "instawork", "sertis", "appier",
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
                        screen.role(item, categories_for(CS_ROLES), [])
                        and evaluate_internship_eligibility(
                            raw.title,
                            employment_type=raw.employment_type,
                            description=raw.description,
                            deadline=raw.deadline,
                        ).is_internship
                    ):
                        matches.append([item.title[:100], item.location, item.external_id])
                print("BOARD", provider, key, len(rows), india, json.dumps(matches[:8]), flush=True)
            except Exception as error:
                print("UNVERIFIED", provider, key, type(error).__name__, flush=True)


if __name__ == "__main__":
    asyncio.run(audit())
