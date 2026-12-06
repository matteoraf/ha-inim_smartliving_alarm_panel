"""Zones bypassed to arm are included again when one of their areas is disarmed.

The fake 1050's zone 1 (slot 0) is in area 1 and zone 37 (slot 112) in
area 3. A disarm "from outside" changes the fake panel's area modes
directly, as a keypad would.
"""

import asyncio
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_FINAL_WRITE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
import pytest
from pytest_homeassistant_custom_component.common import async_capture_events

from custom_components.inim_smartliving_alarm.bypass_memory import storage_key
from custom_components.inim_smartliving_alarm.const import (
    DATA_BYPASS_MEMORY,
    DATA_COORDINATOR,
    DATA_PANEL,
    DOMAIN,
)
from custom_components.inim_smartliving_alarm.polling import PollGroup
from custom_components.inim_smartliving_alarm.transport.base import TransportError

from .conftest import add_entry
from .fake_panel import FakePanel, const as c
from .test_arm_with_bypass import log_commands, refuse_bypass

pytestmark = pytest.mark.usefixtures("socket_enabled")

EVENT = "inim_smartliving_alarm_zones_not_ready"


async def arm_with_bypass(
    hass: HomeAssistant, entry: ConfigEntry, areas: list[int]
) -> None:
    await hass.services.async_call(
        DOMAIN,
        "arm_area",
        {
            "config_entry_id": entry.entry_id,
            "areas": areas,
            "mode": "total",
            "bypass_not_ready": True,
        },
        blocking=True,
    )
    await settle(hass)


async def refresh(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """A full read of the panel, then whatever it starts."""
    await hass.data[DOMAIN][entry.entry_id][DATA_COORDINATOR].async_refresh()
    await settle(hass)


async def settle(hass: HomeAssistant) -> None:
    await hass.async_block_till_done(wait_background_tasks=True)


async def write_storage(hass: HomeAssistant) -> None:
    """Write the delayed saves now, as Home Assistant does when it stops."""
    hass.bus.async_fire(EVENT_HOMEASSISTANT_FINAL_WRITE)
    await settle(hass)


def remembered(hass: HomeAssistant, entry: ConfigEntry) -> dict[int, Any]:
    memory = hass.data[DOMAIN][entry.entry_id][DATA_BYPASS_MEMORY]
    return {record.zone: record for record in memory.zones}


def issue(hass: HomeAssistant, entry: ConfigEntry) -> ir.IssueEntry | None:
    return ir.async_get(hass).async_get_issue(
        DOMAIN, f"zones_still_bypassed_{entry.entry_id}"
    )


@pytest.fixture
async def armed(hass: HomeAssistant, panel: FakePanel) -> ConfigEntry:
    """Area 1 armed after bypassing zone 1, which is open."""
    entry = await add_entry(hass, panel)
    panel.state.zone_states[0] = c.ZONE_ALARM
    await arm_with_bypass(hass, entry, [1])
    assert not panel.state.zone_included[0]
    assert set(remembered(hass, entry)) == {1}
    return entry


async def test_disarm_from_outside(
    hass: HomeAssistant,
    panel: FakePanel,
    armed: ConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A keypad disarms area 1: zone 1 is included again, with an event and a
    log line, and forgotten."""
    events = async_capture_events(hass, EVENT)
    await refresh(hass, armed)  # still armed: nothing happens
    assert not panel.state.zone_included[0]
    caplog.set_level(logging.INFO)

    panel.state.area_modes[0] = c.MODE_DISARMED
    await refresh(hass, armed)
    assert panel.state.zone_included[0]
    assert not remembered(hass, armed)
    [event] = events
    assert event.data["action"] == "reincluded"
    assert event.data["target"] == "Area 1"
    assert event.data["zones"] == [{"zone_id": 1, "zone_name": "Zone 1"}]
    assert "included zones 1 again: areas 1 disarmed" in caplog.text


async def test_disarm_from_home_assistant(
    hass: HomeAssistant, panel: FakePanel, armed: ConfigEntry
) -> None:
    await hass.services.async_call(
        DOMAIN,
        "arm_area",
        {"config_entry_id": armed.entry_id, "areas": [1], "mode": "disarm"},
        blocking=True,
    )
    # The refresh the action asks for waits behind the arming's; the next
    # read of the areas sees the disarm
    await refresh(hass, armed)
    assert panel.state.zone_included[0]
    assert not remembered(hass, armed)


async def test_kept_across_a_restart(
    hass: HomeAssistant,
    panel: FakePanel,
    armed: ConfigEntry,
    hass_storage: dict[str, Any],
) -> None:
    """Stored a moment later; reloaded with the entry; included at the
    disarm after the restart."""
    await write_storage(hass)
    stored = hass_storage[storage_key(armed.entry_id)]["data"]["zones"]
    assert stored == [
        {
            "zone": 1,
            "areas": [1],
            "bypassed_at": stored[0]["bypassed_at"],
            "armed_seen": True,
            "refused": False,
        }
    ]
    assert await hass.config_entries.async_unload(armed.entry_id)
    panel.state.area_modes[0] = c.MODE_DISARMED  # disarmed meanwhile
    assert await hass.config_entries.async_setup(armed.entry_id)
    await settle(hass)
    assert set(remembered(hass, armed)) == {1}
    # The read at setup started before the zones were loaded: the next one
    await refresh(hass, armed)
    assert panel.state.zone_included[0]
    assert not remembered(hass, armed)


async def test_partial_disarm(hass: HomeAssistant, panel: FakePanel) -> None:
    """Only the zones of the areas disarmed are included again."""
    entry = await add_entry(hass, panel)
    panel.state.zone_states[0] = c.ZONE_ALARM  # area 1
    panel.state.zone_states[36] = c.ZONE_ALARM  # area 3
    await arm_with_bypass(hass, entry, [1, 3])
    assert set(remembered(hass, entry)) == {1, 37}

    panel.state.area_modes[2] = c.MODE_DISARMED
    await refresh(hass, entry)
    assert panel.state.zone_included[36]
    assert not panel.state.zone_included[0]
    assert set(remembered(hass, entry)) == {1}


async def test_shared_zone_any_area(hass: HomeAssistant, panel: FakePanel) -> None:
    """A zone of areas 1 and 3 (area 3 armed already) is included again
    when either is disarmed."""
    panel.state.zone_areas[0] = 0b101
    entry = await add_entry(hass, panel)
    panel.state.zone_states[0] = c.ZONE_ALARM
    panel.state.area_modes[2] = c.MODE_AWAY
    await arm_with_bypass(hass, entry, [1])
    assert remembered(hass, entry)[1].areas == (1, 3)
    panel.state.area_modes[2] = c.MODE_DISARMED
    await refresh(hass, entry)
    assert panel.state.zone_included[0]


async def test_refused(
    hass: HomeAssistant, panel: FakePanel, armed: ConfigEntry
) -> None:
    """The panel refuses the include: kept with a repair issue, not tried on
    every update, tried again at the next disarm; the issue goes once it is
    included."""
    refuse_bypass(panel, 0, include=True)
    log = log_commands(panel)
    panel.state.area_modes[0] = c.MODE_DISARMED
    await refresh(hass, armed)
    assert log == [("bypass", 0, False)]
    record = remembered(hass, armed)[1]
    assert record.refused
    assert issue(hass, armed).translation_placeholders["zones"] == "Zone 1"

    await refresh(hass, armed)  # still disarmed: not tried again
    assert log == [("bypass", 0, False)]

    panel.state.area_modes[0] = c.MODE_AWAY
    await refresh(hass, armed)
    panel.state.area_modes[0] = c.MODE_DISARMED
    await refresh(hass, armed)  # a new disarm: tried again
    assert log == [("bypass", 0, False)] * 2

    panel.state.zone_included[0] = True  # the user includes it at a keypad
    await refresh(hass, armed)
    assert not remembered(hass, armed)
    assert issue(hass, armed) is None


async def test_already_included(
    hass: HomeAssistant, panel: FakePanel, armed: ConfigEntry
) -> None:
    """Included between the last inclusion poll and the command session (the
    panel's programming, or the user): the read in the session finds it, no
    command is sent, the zone is forgotten."""
    data = hass.data[DOMAIN][armed.entry_id]
    original = data[DATA_PANEL].reinclude_zones

    async def included_meanwhile(zones):
        panel.state.zone_included[0] = True
        return await original(zones)

    data[DATA_PANEL].reinclude_zones = included_meanwhile
    log = log_commands(panel)
    panel.state.area_modes[0] = c.MODE_DISARMED
    await refresh(hass, armed)
    assert log == []
    assert not remembered(hass, armed)


async def test_included_seen_by_a_poll(
    hass: HomeAssistant, panel: FakePanel, armed: ConfigEntry
) -> None:
    """While armed, an inclusion read after the bypass shows it included."""
    panel.state.zone_included[0] = True
    await refresh(hass, armed)
    assert not remembered(hass, armed)


async def test_readings_from_before_the_bypass_are_not_used(
    hass: HomeAssistant, panel: FakePanel, armed: ConfigEntry
) -> None:
    """Area and inclusion readings that started before the zone was bypassed
    may not show the bypass or the arming."""
    coordinator = hass.data[DOMAIN][armed.entry_id][DATA_COORDINATOR]
    memory = hass.data[DOMAIN][armed.entry_id][DATA_BYPASS_MEMORY]
    since = remembered(hass, armed)[1].since
    panel.state.area_modes[0] = c.MODE_DISARMED
    panel.state.zone_included[0] = True
    memory.async_stop()  # the readings are looked at by hand below
    await coordinator.async_refresh()
    # Mark both readings as started before the bypass
    coordinator.read_started[PollGroup.AREAS] = since - 1
    coordinator.read_started[PollGroup.INCLUSION] = since - 1
    assert memory._check() == []
    assert set(remembered(hass, armed)) == {1}
    # Readings that started after it are used
    coordinator.read_started[PollGroup.INCLUSION] = since + 1
    assert memory._check() == []
    assert not remembered(hass, armed)


async def test_programming_mode_waits(
    hass: HomeAssistant, panel: FakePanel, armed: ConfigEntry
) -> None:
    panel.state.area_modes[0] = c.MODE_DISARMED
    panel.state.in_programming = True
    await refresh(hass, armed)
    assert not panel.state.zone_included[0]
    assert not remembered(hass, armed)[1].refused
    panel.state.in_programming = False
    await refresh(hass, armed)
    assert panel.state.zone_included[0]


async def test_link_down_waits(
    hass: HomeAssistant, panel: FakePanel, armed: ConfigEntry
) -> None:
    """The include fails on the link: tried again on the next update."""
    data = hass.data[DOMAIN][armed.entry_id]
    original = data[DATA_PANEL].reinclude_zones
    calls = 0

    async def failing(zones):
        nonlocal calls
        calls += 1
        raise TransportError("no reply")

    data[DATA_PANEL].reinclude_zones = failing
    panel.state.area_modes[0] = c.MODE_DISARMED
    await refresh(hass, armed)
    assert calls == 1
    assert set(remembered(hass, armed)) == {1}
    assert not remembered(hass, armed)[1].refused
    assert issue(hass, armed) is None
    data[DATA_PANEL].reinclude_zones = original
    await refresh(hass, armed)
    assert panel.state.zone_included[0]
    assert not remembered(hass, armed)


async def test_disarmed_and_armed_between_two_reads(
    hass: HomeAssistant, panel: FakePanel, armed: ConfigEntry
) -> None:
    """The disarm is not seen: the zone stays bypassed until the next one."""
    panel.state.area_modes[0] = c.MODE_DISARMED
    panel.state.area_modes[0] = c.MODE_AWAY
    await refresh(hass, armed)
    assert not panel.state.zone_included[0]
    assert set(remembered(hass, armed)) == {1}
    panel.state.area_modes[0] = c.MODE_DISARMED
    await refresh(hass, armed)
    assert panel.state.zone_included[0]


async def test_one_run_at_a_time(
    hass: HomeAssistant, panel: FakePanel, armed: ConfigEntry
) -> None:
    """An update during a run asks for one more run; no second session."""
    data = hass.data[DOMAIN][armed.entry_id]
    original = data[DATA_PANEL].reinclude_zones
    release = asyncio.Event()
    running = 0
    most = 0

    async def slow(zones):
        nonlocal running, most
        running += 1
        most = max(most, running)
        await release.wait()
        try:
            return await original(zones)
        finally:
            running -= 1

    data[DATA_PANEL].reinclude_zones = slow
    panel.state.area_modes[0] = c.MODE_DISARMED
    coordinator = data[DATA_COORDINATOR]
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    memory = data[DATA_BYPASS_MEMORY]
    assert memory._running
    memory._updated()  # another update while running
    assert memory._again
    release.set()
    await settle(hass)
    assert most == 1
    assert panel.state.zone_included[0]
    assert not memory._running


async def test_not_armed_yet_is_not_included(
    hass: HomeAssistant, panel: FakePanel
) -> None:
    """A zone remembered after a failed rollback (never seen armed) is not
    included while its area stays disarmed; once the area has been armed,
    the next disarm includes it."""
    entry = await add_entry(hass, panel)
    panel.state.zone_states[0] = c.ZONE_ALARM
    panel.state.execute_arm = lambda payload: c.RESULT_CODE_NOT_ENABLED
    refuse_bypass(panel, 0, include=True)
    with pytest.raises(Exception):  # noqa: B017 - the refusal is tested elsewhere
        await arm_with_bypass(hass, entry, [1])
    log = log_commands(panel)
    await refresh(hass, entry)
    assert log == []
    assert remembered(hass, entry)[1].refused

    panel.state.execute_bypass = type(panel.state).execute_bypass.__get__(panel.state)
    panel.state.area_modes[0] = c.MODE_AWAY
    await refresh(hass, entry)
    panel.state.area_modes[0] = c.MODE_DISARMED
    await refresh(hass, entry)
    assert panel.state.zone_included[0]
    assert issue(hass, entry) is None


async def test_removed_with_the_entry(
    hass: HomeAssistant, armed: ConfigEntry, hass_storage: dict[str, Any]
) -> None:
    await write_storage(hass)
    assert storage_key(armed.entry_id) in hass_storage
    assert await hass.config_entries.async_remove(armed.entry_id)
    await settle(hass)
    assert storage_key(armed.entry_id) not in hass_storage
