"""A fake ReefVista server (invented values only) answering the MCP calls of the integration."""

from __future__ import annotations

import copy
import json
from typing import Any

import pytest

from homeassistant.const import CONF_TOKEN, CONF_URL
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker, AiohttpClientMockResponse

from custom_components.reefvista.const import DOMAIN

URL = "http://reef.test:8585"
TOKEN = "rv_test-key"

# 2026-01-02 10:00:00 UTC and 2026-01-01 08:00:00 UTC
TIME_1 = 1767348000
TIME_2 = 1767254400

# sampling dates of two invented ICP analyses: 2025-12-01 and 2026-02-01 (after the home tests), 10:00 UTC
ICP_OLD = 1764583200
ICP_NEW = 1769940000

TANKS = [{"id": 1, "name": "Demo Reef", "volume": 300, "sortOrder": 0},
         {"id": 2, "name": "Frag Tank", "volume": 80, "sortOrder": 1}]


def overview(tank_id: int) -> dict[str, Any]:
    return {
        "tankId": tank_id,
        "tanks": TANKS,
        "latest": {"id": 7, "time": TIME_1, "calcium": 430, "kh": 7.6},
        "latestPerValue": {
            "calcium": {"time": TIME_1, "value": 430},
            "kh": {"time": TIME_1, "value": 7.6},
            "nitrate": {"time": TIME_2, "value": 12},
            "temperature": {"time": TIME_2, "value": 25.2},
            "ph": {"time": TIME_2, "value": 8.1},
        },
        "parameters": [
            {"id": "calcium", "name": "Calcium", "unit": "mg/l", "decimals": 0, "min": 400, "max": 450},
            {"id": "kh", "name": "KH", "unit": "°dKH", "decimals": 1, "min": 7, "max": 10},
            {"id": "nitrate", "name": "Nitrat", "unit": "mg/l", "decimals": 1, "min": 2, "max": 10},
            {"id": "phosphate", "name": "Phosphat", "unit": "mg/l", "decimals": 3, "min": 0.02, "max": 0.1},
            {"id": "temperature", "name": "Temperatur", "unit": "°C", "decimals": 1, "min": 24, "max": 27},
            {"id": "ph", "name": "pH", "unit": "", "decimals": 1, "min": 7.8, "max": 8.5, "active": False},
            {"id": "sr", "name": "Strontium", "unit": "mg/l", "decimals": 1, "min": 7, "max": 10, "additional": True},
            {"id": "iodine", "name": "Iod", "unit": "mg/l", "decimals": 3, "min": 0.05, "max": 0.09, "additional": True},
            {"id": "sio4", "name": "Silikat", "unit": "mg/l", "decimals": 2, "max": 0.5, "additional": True},
        ],
        "settings": {
            "tankName": next(t["name"] for t in TANKS if t["id"] == tank_id),
            "waterChangeIntervalDays": 14, "waterChangeLiters": 40,
            "dosings": [
                {"agent": "Demo Calcium Mix", "product": "demo-mix", "form": "solution",
                 "parts": [{"component": "1", "name": "Mix", "amount": 30, "unit": "ml", "rhythm": "day"}], "remark": "pump at night"},
                {"agent": "Demo Two Part", "product": "demo-two", "form": "powder",
                 "parts": [{"component": "a", "name": "Part A", "amount": 3, "unit": "scoops", "rhythm": "week"},
                           {"component": "b", "name": "Part B", "amount": None, "unit": "drops", "rhythm": "day"}]},
            ],
        },
    }


# a water change recorded with the salt calculator (in Italian), and a salinity adjustment after it that is no water change
WATER_CHANGE = 1767000000  # 2025-12-29 09:20 UTC


def measurements(tank_id: int) -> list[dict[str, Any]]:
    """Notes of the salt calculator, newest first (like the server)."""
    if tank_id != 1:
        return []
    return [
        {"id": 9, "time": WATER_CHANGE + 86400, "source": "salt", "note": "Salinity adjusted (salt calculator):\n• 1 l"},
        {"id": 8, "time": WATER_CHANGE, "source": "salt", "note": "Cambio d'acqua (calcolatore del sale):\n• 40 l"},
        {"id": 7, "time": WATER_CHANGE - 14 * 86400, "source": "salt", "note": "Water change (salt calculator):\n• 40 l"},
    ]


def icp_analyses() -> list[dict[str, Any]]:
    """Two invented lab analyses, newest sample first (like the server)."""
    return [
        {"id": "fm-1002", "lab": "Fauna Marin", "number": "1002", "date": ICP_NEW, "analysisDate": ICP_NEW + 259200,
         "values": [{"element": "sr", "status": "measured", "value": 11.2},
                    {"element": "ca", "status": "measured", "value": 470},
                    {"element": "i", "status": "notDetectable"},
                    {"element": "po4", "status": "notMeasured"},
                    {"element": "sio4", "status": "measured", "value": 0.3}]},
        {"id": "tm-2001", "lab": "Tropic Marin", "number": "2001", "date": ICP_OLD,
         "values": [{"element": "sr", "status": "measured", "value": 8.4},
                    {"element": "i", "status": "measured", "value": 0.061}]},
    ]


class FakeServer:
    """Answers POST /mcp like the ReefVista server; tests change `overviews` or `status`."""

    def __init__(self) -> None:
        self.overviews = {t["id"]: overview(t["id"]) for t in TANKS}
        self.tanks = copy.deepcopy(TANKS)
        self.icp = {1: icp_analyses(), 2: []}
        self.measurements = {t["id"]: measurements(t["id"]) for t in TANKS}
        self.status = 200
        self.calls: list[dict[str, Any]] = []

    async def handle(self, method, url, data) -> AiohttpClientMockResponse:
        self.calls.append(data)
        if self.status != 200:
            return AiohttpClientMockResponse(method, url, status=self.status)
        rpc_id = data["id"]
        if data["method"] == "initialize":
            result = {"protocolVersion": "2025-06-18", "serverInfo": {"name": "reefvista", "version": "2026.12.0"}}
        else:
            name, args = data["params"]["name"], data["params"]["arguments"]
            answer = (self.tanks if name == "list_tanks" else self.icp[args["tank"]] if name == "list_icp_analyses"
                      else self.measurements[args["tank"]] if name == "list_measurements" else self.overviews[args["tank"]])
            result = {"content": [{"type": "text", "text": json.dumps(answer)}], "isError": False}
        return AiohttpClientMockResponse(method, url, json={"jsonrpc": "2.0", "id": rpc_id, "result": result})


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture
def server(aioclient_mock: AiohttpClientMocker) -> FakeServer:
    fake = FakeServer()
    aioclient_mock.post(f"{URL}/mcp", side_effect=fake.handle)
    return fake


@pytest.fixture
def entry() -> MockConfigEntry:
    return MockConfigEntry(domain=DOMAIN, title="ReefVista", unique_id=URL, data={CONF_URL: URL, CONF_TOKEN: TOKEN})
