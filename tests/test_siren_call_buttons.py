"""The panel's command buttons: stop the sirens (an alarm reset of every
area of the user code) and clear the call queue."""

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest

from custom_components.inim_smartliving_alarm.api import SmartLivingPanel
from custom_components.inim_smartliving_alarm.errors import (
    CommandFailedError,
    CommandRefusedError,
    PanelProgrammingError,
)
from custom_components.inim_smartliving_alarm.protocol import registers as reg
from custom_components.inim_smartliving_alarm.protocol.commands import encode_pin

from .conftest import accepted, add_entry
from .fake_panel import FakePanel
from .test_api_baseline import api  # noqa: F401  (a fixture)
from .test_command_errors import without_area
from .test_init_baseline import (
    ALARM_PANEL,
    AREA_4_ALARM,
    AREA_4_ALARM_MEMORY,
    call,
    entity_id_for,
    refresh,
    state_of,
)
from .test_panel_events import capture

pytestmark = pytest.mark.usefixtures("socket_enabled")

STOP_SIRENS = ("button", "_stop_sirens")
CLEAR_CALL_QUEUE = ("button", "_clear_call_queue")


def stop_writes(panel: FakePanel) -> list[bytes]:
    """The payloads written to the stop sirens / clear calls register."""
    return [
        r.payload
        for r in panel.requests
        if r.write and r.address == reg.STOP_SIRENS_OR_CALLS
    ]


async def test_buttons(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """IDs, names and icons; controls, enabled by default."""
    registry = er.async_get(hass)
    expected = {
        STOP_SIRENS: (
            "button.test_panel_stop_sirens",
            "Stop sirens and reset alarms",
            "mdi:alarm-light-off",
        ),
        CLEAR_CALL_QUEUE: (
            "button.test_panel_clear_call_queue",
            "Clear call queue",
            "mdi:phone-cancel",
        ),
    }
    for entity, (entity_id, name, icon) in expected.items():
        assert entity_id_for(hass, entry, entity) == entity_id
        found = registry.async_get(entity_id)
        assert found.unique_id == f"{entry.entry_id}{entity[1]}"
        assert found.disabled_by is None
        assert found.entity_category is None
        assert found.icon is None  # the entity's own icon, not one set by hand
        state = hass.states.get(entity_id)
        assert state.attributes["friendly_name"] == f"Test Panel {name}"
        assert state.attributes["icon"] == icon


async def test_api_sends_one_write_each(
    api: SmartLivingPanel,  # noqa: F811
    panel: FakePanel,
) -> None:
    """Stop sirens is WHAT 0, clear call queue WHAT 1, with the PIN."""
    panel.requests.clear()
    assert await accepted(api.stop_sirens()) is True
    assert await accepted(api.clear_call_queue()) is True
    pin = encode_pin("1234")
    assert stop_writes(panel) == [pin + b"\x00", pin + b"\x01"]
    assert panel.state.calls_cleared == 1


async def test_stop_sirens_resets_every_area_of_the_code(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel
) -> None:
    """A live alarm ends and the memories are cleared, in the code's areas
    only; the reset is told by the Arming event entity."""
    told = capture(hass, entry)
    without_area(panel, 0, 7)  # the user code may not use area 7
    panel.state.area_alarm = 1 << 3 | 1 << 6  # areas 4 and 7
    panel.state.area_alarm_memory = 1 << 1 | 1 << 3 | 1 << 6  # areas 2, 4, 7
    panel.state.area_tamper_memory = 1 << 1  # area 2
    panel.state.zone_memory[35] = True  # zone 36, area 7
    await refresh(hass, entry)
    assert state_of(hass, entry, ALARM_PANEL) == "triggered"

    await call(hass, entry, "button", "press", STOP_SIRENS)
    await hass.async_block_till_done()

    assert panel.state.area_alarm == 1 << 6
    assert panel.state.area_alarm_memory == 1 << 6
    assert panel.state.area_tamper_memory == 0
    assert state_of(hass, entry, AREA_4_ALARM) == "off"
    assert state_of(hass, entry, AREA_4_ALARM_MEMORY) == "off"
    resets = [(group, kind) for group, kind, _ in told if kind.startswith("area_alarm")]
    assert resets == [("arming", "area_alarm_memory_reset")]


async def test_clear_call_queue(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel
) -> None:
    """The command reaches the panel once and changes nothing else."""
    panel.state.area_alarm_memory = 1 << 3
    await refresh(hass, entry)
    await call(hass, entry, "button", "press", CLEAR_CALL_QUEUE)
    assert panel.state.calls_cleared == 1
    assert panel.state.area_alarm_memory == 1 << 3
    assert state_of(hass, entry, AREA_4_ALARM_MEMORY) == "on"


@pytest.mark.parametrize("button", [STOP_SIRENS, CLEAR_CALL_QUEUE])
async def test_wrong_pin(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel, button
) -> None:
    """A PIN the panel does not accept is a refusal; nothing is done."""
    panel.state.area_alarm_memory = 1 << 3
    panel.state.pins[0] = "9999"
    with pytest.raises(CommandRefusedError) as err:
        await call(hass, entry, "button", "press", button)
    assert err.value.translation_key == "refused_invalid_code"
    assert panel.state.area_alarm_memory == 1 << 3
    assert panel.state.calls_cleared == 0


async def test_installer_code_is_refused(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel
) -> None:
    """The installer code gets the same refusal as a wrong PIN (setup accepts
    only a user code; here the PIN became the installer's on the panel)."""
    panel.state.pins[0] = None
    panel.state.installer_pin = "1234"
    panel.state.area_alarm_memory = 1 << 3
    with pytest.raises(CommandRefusedError) as err:
        await call(hass, entry, "button", "press", STOP_SIRENS)
    assert err.value.translation_key == "refused_invalid_code"
    assert panel.state.area_alarm_memory == 1 << 3


@pytest.mark.parametrize("button", [STOP_SIRENS, CLEAR_CALL_QUEUE])
async def test_programming_mode(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel, button
) -> None:
    """Not sent while the panel is in programming mode."""
    panel.requests.clear()
    panel.state.in_programming = True
    with pytest.raises(PanelProgrammingError) as err:
        await call(hass, entry, "button", "press", button)
    assert err.value.translation_key == "panel_programming"
    assert stop_writes(panel) == []


async def test_command_failed(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel
) -> None:
    """A reply that cannot be read is a failure; the panel is read after it."""
    panel.corrupt_replies = 1
    panel.state.area_alarm_memory = 1 << 3  # not read yet
    with pytest.raises(CommandFailedError) as err:
        await call(hass, entry, "button", "press", STOP_SIRENS)
    assert err.value.translation_key == "command_failed"
    assert str(err.value).startswith(
        "The command for Stop sirens and reset alarms could not be completed"
    )
    await hass.async_block_till_done()
    assert state_of(hass, entry, AREA_4_ALARM_MEMORY) == "on"


async def test_debug_logs_never_hold_the_pin(
    hass: HomeAssistant, panel: FakePanel, caplog: pytest.LogCaptureFixture
) -> None:
    """Both buttons at debug level: frames logged, the PIN masked."""
    pin = "918273"
    panel.state.pins[0] = pin
    caplog.set_level(logging.DEBUG)
    entry = await add_entry(hass, panel, pin=pin)
    await call(hass, entry, "button", "press", STOP_SIRENS)
    await call(hass, entry, "button", "press", CLEAR_CALL_QUEUE)
    await hass.async_block_till_done()
    text = caplog.text
    assert "| ** ** ** ** ** **" in text
    for secret in (pin, encode_pin(pin).hex(" "), encode_pin(pin).hex()):
        assert secret not in text, secret
    assert await hass.config_entries.async_unload(entry.entry_id)
