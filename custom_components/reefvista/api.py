"""Client of the ReefVista server's read-only MCP endpoint (`POST /mcp`, JSON-RPC 2.0, answers as plain JSON).

The integration uses the same read key as AI agents (Settings → AI agents (MCP) in ReefVista). A read key opens only `/mcp`,
never the rest of the API, and nothing on the server can be changed with it.
"""

from __future__ import annotations

import asyncio
import itertools
import json
from typing import Any

import aiohttp

TIMEOUT_SECONDS = 20


class ReefVistaError(Exception):
    """The server answered, but not with what was asked for."""


class CannotConnect(ReefVistaError):
    """The server is not reachable."""


class InvalidAuth(ReefVistaError):
    """The read key is wrong or was revoked (HTTP 401)."""


class HostNotAllowed(ReefVistaError):
    """The server refuses the name it was called by (HTTP 403, protection against DNS rebinding)."""


def normalize_url(url: str) -> str:
    """Server address as entered, with http:// added and without a trailing slash or /mcp."""
    url = url.strip().rstrip("/")
    if "://" not in url:
        url = "http://" + url
    if url.endswith("/mcp"):
        url = url[: -len("/mcp")]
    return url


class ReefVistaClient:
    """Calls the tools of the ReefVista MCP server."""

    def __init__(self, session: aiohttp.ClientSession, url: str, token: str, language: str | None = None) -> None:
        self._session = session
        self.url = normalize_url(url)
        self._token = token
        self._language = language
        self._ids = itertools.count(1)

    async def _rpc(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {self._token}", "Accept": "application/json"}
        if self._language:
            # Names of the values and units in the language of Home Assistant (the server knows de, it, en; others get English)
            headers["Accept-Language"] = self._language
        body = {"jsonrpc": "2.0", "id": next(self._ids), "method": method, "params": params}
        try:
            async with asyncio.timeout(TIMEOUT_SECONDS):
                response = await self._session.post(f"{self.url}/mcp", json=body, headers=headers)
                async with response:
                    if response.status == 401:
                        raise InvalidAuth
                    if response.status == 403:
                        raise HostNotAllowed
                    if response.status != 200:
                        raise ReefVistaError(f"HTTP {response.status}")
                    try:
                        answer = await response.json(content_type=None)
                    except (aiohttp.ContentTypeError, json.JSONDecodeError, UnicodeDecodeError) as err:
                        raise ReefVistaError("No JSON answer – is this a ReefVista server?") from err
        except (aiohttp.ClientError, TimeoutError) as err:
            raise CannotConnect(str(err)) from err
        if not isinstance(answer, dict):
            raise ReefVistaError("Unexpected answer")
        if "error" in answer:
            raise ReefVistaError(str(answer["error"].get("message", answer["error"])))
        result = answer.get("result")
        if not isinstance(result, dict):
            raise ReefVistaError("Unexpected answer")
        return result

    async def server_version(self) -> str | None:
        """Version of the ReefVista server (from `initialize`)."""
        result = await self._rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                                "clientInfo": {"name": "home-assistant-reefvista", "version": "0.1.2"}})
        return result.get("serverInfo", {}).get("version")

    async def call(self, tool: str, arguments: dict[str, Any] | None = None) -> Any:
        """Call a tool and return its answer decoded from JSON."""
        result = await self._rpc("tools/call", {"name": tool, "arguments": arguments or {}})
        content = result.get("content") or []
        text = content[0].get("text", "") if content and isinstance(content[0], dict) else ""
        if result.get("isError"):
            raise ReefVistaError(text or "Tool error")
        try:
            return json.loads(text)
        except json.JSONDecodeError as err:
            raise ReefVistaError("Unexpected answer") from err

    async def tanks(self) -> list[dict[str, Any]]:
        """All tanks of the server (id, name, volume …)."""
        tanks = await self.call("list_tanks")
        if not isinstance(tanks, list):
            raise ReefVistaError("Unexpected answer")
        return tanks

    async def overview(self, tank: int) -> dict[str, Any]:
        """Latest value per parameter with its time, target ranges and units of one tank."""
        overview = await self.call("get_overview", {"tank": tank})
        if not isinstance(overview, dict):
            raise ReefVistaError("Unexpected answer")
        return overview

    async def measurements(self, tank: int, since: float, limit: int = 1000) -> list[dict[str, Any]]:
        """Measurements and notes of one tank since a time (Unix seconds), newest first."""
        measurements = await self.call("list_measurements", {"tank": tank, "since": str(int(since)), "limit": limit})
        if not isinstance(measurements, list):
            raise ReefVistaError("Unexpected answer")
        return measurements

    async def icp_analyses(self, tank: int) -> list[dict[str, Any]]:
        """ICP lab analyses of one tank, newest sample first, with every element's value and status."""
        analyses = await self.call("list_icp_analyses", {"tank": tank})
        if not isinstance(analyses, list):
            raise ReefVistaError("Unexpected answer")
        return analyses
