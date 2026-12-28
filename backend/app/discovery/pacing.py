"""One request budget per ATS in a discovery run, including pages, retries and details."""

import asyncio
import math
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime


def retry_delay(header):
    try:
        seconds = float(header)
    except (TypeError, ValueError):
        try:
            seconds = (parsedate_to_datetime(header) - datetime.now(UTC)).total_seconds()
        except (TypeError, ValueError, OverflowError, AttributeError):
            return 1.0
    return max(0.0, seconds) if math.isfinite(seconds) else 1.0


class ProviderGate:
    def __init__(self, interval=0.25):
        self.interval = interval
        self.slots = asyncio.Semaphore(2)
        self.lock = asyncio.Lock()
        self.next_start = 0.0

    async def get(self, client, url):
        from app.discovery.base import ConnectorError

        clock = asyncio.get_running_loop().time
        async with self.slots:
            async with self.lock:
                while (wait := self.next_start - clock()) > 0:
                    if wait > 5:
                        raise ConnectorError("rate_limited", "Provider requested a longer cooldown")
                    await asyncio.sleep(wait)
                self.next_start = clock() + self.interval
            response = await client.get(url)
            if response.status_code == 429:
                self.next_start = max(
                    self.next_start, clock() + retry_delay(response.headers.get("Retry-After"))
                )
            return response
