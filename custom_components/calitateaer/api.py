"""RNMCA API client with a process-wide answer cache.

The cache key in hass.data is deliberately NOT prefixed with the variant's
domain: the test variants run side by side with the same credentials, and
they must share one answer per hour instead of calling the API three times.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time

import aiohttp

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import API_BASE_URL, MIN_FETCH_SECONDS

_LOGGER = logging.getLogger(__name__)

SHARED_KEY = "calitateaer_shared_api"
INTERVALS = ["3h", "12h", "24h", "3d", "7d"]
CHUNK = 100


class AuthError(Exception):
    """Credentials rejected."""


class ApiError(Exception):
    """Any other API failure."""


def _shared(hass: HomeAssistant) -> dict:
    return hass.data.setdefault(SHARED_KEY, {"cache": {}, "locks": {}})


class RnmcaApi:
    """Thin client. Every answer is cached for 55 minutes per user and request."""

    def __init__(self, hass: HomeAssistant, username: str, password: str) -> None:
        self.hass = hass
        self.username = username
        self._auth = aiohttp.BasicAuth(username, password)

    async def _request(self, method: str, path: str, body=None, timeout: int = 90, ttl: int = MIN_FETCH_SECONDS):
        shared = _shared(self.hass)
        key = (self.username, method, path, json.dumps(body, sort_keys=True) if body is not None else None)
        lock = shared["locks"].setdefault(key, asyncio.Lock())
        async with lock:
            held = shared["cache"].get(key)
            if held and time.time() - held[0] < ttl:
                return held[1]
            session = async_get_clientsession(self.hass)
            url = f"{API_BASE_URL}{path}"
            try:
                async with asyncio.timeout(timeout):
                    async with session.request(
                        method, url, auth=self._auth, json=body,
                        headers={"Accept-Encoding": "gzip", "Accept": "application/json"},
                    ) as response:
                        if response.status in (401, 403):
                            raise AuthError(f"RNMCA rejected the credentials ({response.status})")
                        if response.status == 429:
                            raise ApiError("RNMCA rate limit reached (429), will retry next hour")
                        response.raise_for_status()
                        data = await response.json(content_type=None)
            except (AuthError, ApiError):
                raise
            except (aiohttp.ClientError, TimeoutError) as err:
                raise ApiError(f"{method} {path}: {err}") from err
            shared["cache"][key] = (time.time(), data)
            return data

    def cached_recent(self, network_id) -> tuple[str, dict] | None:
        """A fresh recent answer for this network with any interval, widest first."""
        shared = _shared(self.hass)
        for interval in reversed(INTERVALS):
            path = f"/simplified/data/recent/network?networkId={network_id}&intervalCode={interval}"
            held = shared["cache"].get((self.username, "GET", path, None))
            if held and time.time() - held[0] < MIN_FETCH_SECONDS:
                return interval, held[1]
        return None

    async def config(self) -> dict:
        return await self._request("GET", "/simplified/config/all?lastReceivedVersion=-1")

    async def recent(self, network_id, interval: str) -> dict:
        """Recent data for a network. Reuses any fresh answer that covers ``interval``."""
        held = self.cached_recent(network_id)
        if held and INTERVALS.index(held[0]) >= INTERVALS.index(interval):
            return held[1]
        return await self._request(
            "GET", f"/simplified/data/recent/network?networkId={network_id}&intervalCode={interval}", timeout=120
        )

    async def index_history(self, location_ids: list, start_ms: int, end_ms: int) -> list:
        """Hourly index history for many locations, 100 per request."""
        out = []
        ids = sorted(int(item) for item in location_ids)
        for offset in range(0, len(ids), CHUNK):
            body = {"locationIds": ids[offset:offset + CHUNK], "startTimestamp": start_ms, "endTimestamp": end_ms}
            data = await self._request(
                "POST", "/index/data/arbitrary/locations", body=body, timeout=180, ttl=6 * 3600
            )
            out.extend(locations_data(data))
        return out


def locations_data(raw) -> list:
    if not raw:
        return []
    if isinstance(raw, list):
        return raw
    if "locationsData" in raw:
        return raw["locationsData"] or []
    inner = raw.get("data")
    if isinstance(inner, dict):
        return inner.get("locationsData") or []
    return []
