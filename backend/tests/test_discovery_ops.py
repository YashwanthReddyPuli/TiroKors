import asyncio
from collections import Counter

import httpx
import pytest

from app.discovery.base import ConnectorError
from app.discovery.india_expansion.audit_boards import audited_boards
from app.discovery.pacing import ProviderGate, retry_delay
from app.discovery.registry import get_full_source_catalog


def test_verified_audit_subset():
    audited = audited_boards()
    assert Counter(b.source_type for b in audited) == {
        "greenhouse": 22,
        "ashby": 10,
        "lever": 6,
        "smartrecruiters": 12,
    }
    enabled = [s for s in get_full_source_catalog() if s.enabled and s.provider != "manual"]
    ids = {(s.provider, s.external_key.casefold()) for s in enabled}
    assert len(ids) == len(enabled) >= 126
    assert all((b.source_type, b.verified_board_id.casefold()) in ids for b in audited)
    assert ("smartrecruiters", "phonepelimited") in ids
    assert not ids.intersection(
        {("greenhouse", x) for x in ("postman", "phonepeindia", "coursera", "enterpret")}
    )


def test_gate_limits_and_honors_cooldown():
    class Fake:
        active = peak = 0

        async def get(self, url):
            self.active += 1
            self.peak = max(self.active, self.peak)
            await asyncio.sleep(0.01)
            self.active -= 1
            return httpx.Response(429 if url == "limit" else 200, headers={"Retry-After": "300"})

    async def run():
        client = Fake()
        gate = ProviderGate(0.001)
        await asyncio.gather(*(gate.get(client, "ok") for _ in range(6)))
        assert client.peak == 2
        await gate.get(client, "limit")
        with pytest.raises(ConnectorError, match="cooldown"):
            await gate.get(client, "ok")
        assert (await ProviderGate().get(client, "ok")).status_code == 200

    asyncio.run(run())
    assert retry_delay("not a date") == 1 and retry_delay("-1") == 0
