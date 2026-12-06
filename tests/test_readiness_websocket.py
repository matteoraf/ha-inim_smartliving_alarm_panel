"""The readiness websocket commands: predictions pushed, and the panel's check.

On the fake 1050, zone 37 is in area 3 and scenario 1 arms areas 1-7.
"""

import asyncio
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.inim_smartliving_alarm import card_readiness
from custom_components.inim_smartliving_alarm.const import (
    DATA_COORDINATOR,
    DOMAIN,
)

from .conftest import add_entry
from .fake_panel import FakePanel, const as c

pytestmark = [pytest.mark.usefixtures("socket_enabled"), pytest.mark.real_http]

PREFIX = f"{DOMAIN}/readiness"


def not_ready_reads(panel: FakePanel) -> int:
    return sum(1 for request in panel.requests if request.address == c.RAM_NOT_READY)


async def refresh(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.data[DOMAIN][entry.entry_id][DATA_COORDINATOR].async_refresh()
    await hass.async_block_till_done(wait_background_tasks=True)


@pytest.fixture
async def home(hass: HomeAssistant, panel: FakePanel) -> ConfigEntry:
    panel.state.zone_states[36] = c.ZONE_ALARM
    return await add_entry(hass, panel)


async def test_subscribe_pushes_predictions(
    hass: HomeAssistant,
    home: ConfigEntry,
    panel: FakePanel,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """A snapshot at once, then a push when the prediction changes; no panel
    reads."""
    client = await hass_ws_client(hass)
    requests = len(panel.requests)
    await client.send_json_auto_id(
        {"type": f"{PREFIX}/subscribe", "entry_id": home.entry_id}
    )
    assert (await client.receive_json())["success"]
    first = (await client.receive_json())["event"]
    assert len(panel.requests) == requests
    assert first["areas"]["3"] == [37]
    assert first["areas"]["1"] == []
    assert first["scenarios"]["1"] == [37]
    assert "2" not in first["scenarios"]  # disarms only
    assert first["reinclude"] == []

    panel.state.zone_states[36] = c.ZONE_REST
    await refresh(hass, home)
    pushed = (await client.receive_json())["event"]
    assert pushed["areas"]["3"] == []
    assert pushed["scenarios"]["1"] == []


async def test_subscribe_leaves_out_armed_areas(
    hass: HomeAssistant,
    home: ConfigEntry,
    panel: FakePanel,
    hass_ws_client: WebSocketGenerator,
) -> None:
    panel.state.area_modes[2] = c.MODE_AWAY
    await refresh(hass, home)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id(
        {"type": f"{PREFIX}/subscribe", "entry_id": home.entry_id}
    )
    await client.receive_json()
    snapshot = (await client.receive_json())["event"]
    assert "3" not in snapshot["areas"]


async def test_subscribe_pushes_zones_to_include_again(
    hass: HomeAssistant,
    home: ConfigEntry,
    panel: FakePanel,
    hass_ws_client: WebSocketGenerator,
) -> None:
    client = await hass_ws_client(hass)
    await client.send_json_auto_id(
        {"type": f"{PREFIX}/subscribe", "entry_id": home.entry_id}
    )
    await client.receive_json()
    await client.receive_json()
    await hass.services.async_call(
        DOMAIN,
        "arm_area",
        {
            "config_entry_id": home.entry_id,
            "areas": [3],
            "mode": "total",
            "bypass_not_ready": True,
        },
        blocking=True,
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    found: list[dict[str, Any]] = []
    while not any(event["reinclude"] for event in found):
        found.append((await client.receive_json())["event"])
    assert found[-1]["reinclude"] == [{"zone": 37, "refused": False}]


async def test_predict(
    hass: HomeAssistant,
    home: ConfigEntry,
    panel: FakePanel,
    hass_ws_client: WebSocketGenerator,
) -> None:
    client = await hass_ws_client(hass)
    requests = len(panel.requests)
    await client.send_json_auto_id(
        {
            "type": f"{PREFIX}/predict",
            "entry_id": home.entry_id,
            "area_modes": {"1": "total", "3": "partial"},
        }
    )
    reply = await client.receive_json()
    assert reply["result"] == {"zones": [37]}
    await client.send_json_auto_id(
        {
            "type": f"{PREFIX}/predict",
            "entry_id": home.entry_id,
            "area_modes": {"1": "total", "3": "keep"},
        }
    )
    assert (await client.receive_json())["result"] == {"zones": []}
    assert len(panel.requests) == requests


async def test_check_asks_the_panel_once(
    hass: HomeAssistant,
    home: ConfigEntry,
    panel: FakePanel,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """The same target again within a second: the same answer, no new read."""
    client = await hass_ws_client(hass)
    message = {
        "type": f"{PREFIX}/check",
        "entry_id": home.entry_id,
        "area_modes": {"3": "total"},
    }
    reads = not_ready_reads(panel)
    await client.send_json_auto_id(message)
    assert (await client.receive_json())["result"] == {"zones": [37]}
    await client.send_json_auto_id(message)
    assert (await client.receive_json())["result"] == {"zones": [37]}
    assert not_ready_reads(panel) == reads + 1

    await client.send_json_auto_id(
        {"type": f"{PREFIX}/check", "entry_id": home.entry_id, "scenario": 1}
    )
    assert (await client.receive_json())["result"] == {"zones": [37]}
    assert not_ready_reads(panel) == reads + 2


async def test_check_errors(
    hass: HomeAssistant, home: ConfigEntry, hass_ws_client: WebSocketGenerator
) -> None:
    client = await hass_ws_client(hass)
    for message in (
        {"entry_id": home.entry_id, "area_modes": {"15": "total"}},
        {"entry_id": home.entry_id, "scenario": 31},
        {"entry_id": "nope", "scenario": 1},
    ):
        await client.send_json_auto_id({"type": f"{PREFIX}/check", **message})
        reply = await client.receive_json()
        assert not reply["success"]
        assert reply["error"]["code"] == "not_found", message
    await client.send_json_auto_id(
        {"type": f"{PREFIX}/check", "entry_id": home.entry_id}
    )
    assert (await client.receive_json())["error"]["code"] == "invalid_format"


async def test_any_user(
    hass: HomeAssistant,
    home: ConfigEntry,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_access_token: str,
) -> None:
    client = await hass_ws_client(hass, hass_read_only_access_token)
    await client.send_json_auto_id(
        {
            "type": f"{PREFIX}/predict",
            "entry_id": home.entry_id,
            "area_modes": {"3": "total"},
        }
    )
    assert (await client.receive_json())["success"]


async def test_panel_checks_one_at_a_time() -> None:
    """Two checks of one target at once share one read; another target
    reads on its own; an answer is reused for a second only."""
    now = 100.0
    checks = card_readiness.PanelChecks(clock=lambda: now)
    reads: list[str] = []

    async def read(name: str) -> frozenset[int]:
        reads.append(name)
        return frozenset({1})

    first, second = await asyncio.gather(
        checks.check("a", lambda: read("a")), checks.check("a", lambda: read("a"))
    )
    assert first == second == {1}
    assert reads == ["a"]
    await checks.check("b", lambda: read("b"))
    assert reads == ["a", "b"]
    now += 0.5
    await checks.check("a", lambda: read("a"))
    assert reads == ["a", "b"]
    now += card_readiness.CHECK_REUSE
    await checks.check("a", lambda: read("a"))
    assert reads == ["a", "b", "a"]


async def test_snapshot_without_zone_records(
    hass: HomeAssistant, panel: FakePanel
) -> None:
    """Nothing can be predicted without the stored zone records: empty lists."""
    entry = await add_entry(hass, panel)
    status = hass.data[DOMAIN][entry.entry_id][DATA_COORDINATOR].data.status
    snapshot = card_readiness.snapshot(entry.options, {}, status)
    assert snapshot == {"scenarios": {}, "areas": {}}


async def test_check_counts_zones_of_areas_armed_together(
    hass: HomeAssistant, panel: FakePanel, hass_ws_client: WebSocketGenerator
) -> None:
    """Zone 1 of areas 1 and 3: listed for both together, not for area 1
    alone (area 3 stays disarmed)."""
    panel.state.zone_areas[0] = 0b101
    entry = await add_entry(hass, panel)
    panel.state.zone_states[0] = c.ZONE_ALARM
    await refresh(hass, entry)
    client = await hass_ws_client(hass)
    for area_modes, zones in (
        ({"1": "total", "3": "total"}, [1]),
        ({"1": "total"}, []),
    ):
        await client.send_json_auto_id(
            {
                "type": f"{PREFIX}/check",
                "entry_id": entry.entry_id,
                "area_modes": area_modes,
            }
        )
        assert (await client.receive_json())["result"] == {"zones": zones}


async def test_checks_dropped_on_unload(
    hass: HomeAssistant, home: ConfigEntry, hass_ws_client: WebSocketGenerator
) -> None:
    client = await hass_ws_client(hass)
    await client.send_json_auto_id(
        {"type": f"{PREFIX}/check", "entry_id": home.entry_id, "scenario": 1}
    )
    await client.receive_json()
    kept = hass.data[f"{DOMAIN}_readiness_checks"]
    assert home.entry_id in kept
    assert await hass.config_entries.async_unload(home.entry_id)
    assert home.entry_id not in kept
