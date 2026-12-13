"""The panel's events in Home Assistant's logbook."""

from collections.abc import Callable
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant_custom_component.common import mock_component
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
)

from .fake_panel import FakePanel
from .test_config_flow import unload_all
from .test_panel_events import log, refresh


@pytest.fixture
async def mock_recorder_before_hass(async_test_recorder: Any) -> None:
    """A recorder for these tests, set up before Home Assistant."""


async def test_logbook_lists_each_event(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_client: Callable,
    entry: ConfigEntry,
    panel: FakePanel,
) -> None:
    """Each event told is a logbook entry of its entity, with the time it
    was told as its state."""
    mock_component(hass, "frontend")  # the logbook's panel, not needed here
    assert await async_setup_component(hass, "logbook", {})
    entity_id = "event.test_panel_events_alarms"
    log(panel, 0, agent=36, areas=0b100)
    log(panel, 0, on=False, agent=36, areas=0b100)
    await refresh(hass, entry)
    await async_wait_recording_done(hass)
    states = [state for state in [hass.states.get(entity_id)] if state is not None]
    assert states[0].attributes["event_type"] == "zone_alarm_ended"
    client = await hass_client()
    response = await client.get(f"/api/logbook?entity={entity_id}")
    entries = [e for e in await response.json() if e.get("entity_id") == entity_id]
    assert len(entries) == 2
    assert entries[0]["state"] < entries[1]["state"]  # two state changes
    # From Home Assistant 2026.2 each entry carries its event type, which
    # the logbook shows translated
    if all("attributes" in entry_ for entry_ in entries):
        assert [entry_["attributes"]["event_type"] for entry_ in entries] == [
            "zone_alarm",
            "zone_alarm_ended",
        ]
    await unload_all(hass)
