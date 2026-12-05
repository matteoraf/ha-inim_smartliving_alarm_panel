"""Only what the PIN's user code may do is offered and sent.

The fake 1050's code 2 (PIN 4321) may operate areas 1-7 of the panel's 10.
Zone 33 is put in area 9 only; scenario 5 arms area 9 only and scenario 6
arms areas 1 and 9.
"""

from collections.abc import AsyncGenerator
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import pytest

from custom_components.inim_smartliving_alarm.const import (
    DATA_PANEL,
    DOMAIN,
    EVENT_ZONES_NOT_READY,
    SERVICE_ACTIVATE_SCENARIO,
    SERVICE_ALARM_RESET,
    SERVICE_ARM_AREA,
)
from custom_components.inim_smartliving_alarm.errors import (
    CommandRefusedError,
    NotInUserCodeError,
)

from .conftest import add_entry, items_field
from .fake_panel import FakePanel, const as c
from .test_config_flow import open_options
from .test_init_baseline import ALARM_PANEL, call, entity_id_for, refresh
from .test_zones import has_entity

pytestmark = pytest.mark.usefixtures("socket_enabled")

LIMITED_PIN = "4321"  # code 2: areas 1-7
AREA_9_SWITCH = ("switch", "_area_switch_9")
AREA_9_SELECT = ("select", "_area_mode_select_9")
AREA_1_SWITCH = ("switch", "_area_switch_1")
ZONE_33_SWITCH = ("switch", "_zone_enabled_switch_33")
SCENARIO_5_BUTTON = ("button", "_scenario_button_4")
SCENARIO_5_ACTIVE = ("binary_sensor", "_scenario_4_active_bs")
SCENARIO_6_BUTTON = ("button", "_scenario_button_5")
FAILED_EVENT = f"{DOMAIN}_scenario_activation_failed"


def scenario_record(modes: dict[int, int]) -> bytes:
    """A scenario record: one mode nibble per area (area 1 low nibble)."""
    record = bytearray(c.SCENARIO_RECORD_LENGTH)
    for area, mode in modes.items():
        record[(area - 1) // 2] |= mode << (4 * ((area - 1) % 2))
    return bytes(record)


def outside_the_code(panel: FakePanel) -> None:
    """Zone 33 in area 9 only; scenario 5 arms area 9, scenario 6 areas 1 and 9."""
    panel.state.zone_areas[32] = 1 << 8
    panel.state.scenario_records[4] = scenario_record({9: c.MODE_AWAY})
    panel.state.scenario_records[5] = scenario_record({1: c.MODE_AWAY, 9: c.MODE_AWAY})


def writes(panel: FakePanel) -> int:
    """How many write requests (commands) the fake panel received."""
    return len([request for request in panel.requests if request.write])


def collect(hass: HomeAssistant, event_type: str) -> list[dict[str, Any]]:
    """The data of every event of a type fired from now on."""
    found: list[dict[str, Any]] = []

    def listener(event: Event) -> None:
        found.append(dict(event.data))

    hass.bus.async_listen(event_type, listener)
    return found


@pytest.fixture
async def limited(hass: HomeAssistant, panel: FakePanel) -> AsyncGenerator[ConfigEntry]:
    """An entry with the PIN of code 2, every area, zone and scenario ticked."""
    outside_the_code(panel)
    entry = await add_entry(hass, panel, pin=LIMITED_PIN)
    yield entry
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_area_outside_the_code_refuses_before_sending(
    hass: HomeAssistant, limited: ConfigEntry, panel: FakePanel
) -> None:
    """The switch and the select of area 9 send nothing and run no zone check."""
    not_ready = collect(hass, EVENT_ZONES_NOT_READY)
    panel.state.zone_states[32] = c.ZONE_ALARM  # area 9 has a zone not ready
    await refresh(hass, limited)
    before = writes(panel)
    for service in ("turn_on", "turn_off"):
        with pytest.raises(NotInUserCodeError) as err:
            await call(hass, limited, "switch", service, AREA_9_SWITCH)
        assert err.value.translation_key == "not_in_user_code"
        assert err.value.translation_placeholders == {
            "user_code": "2 - User 2",
            "target": "Area 9",
        }
    with pytest.raises(NotInUserCodeError):
        await hass.services.async_call(
            "select",
            "select_option",
            {
                "entity_id": entity_id_for(hass, limited, AREA_9_SELECT),
                "option": "armed_total",
            },
            blocking=True,
        )
    await hass.async_block_till_done()
    assert writes(panel) == before
    assert not_ready == []
    assert panel.state.area_modes[8] == c.MODE_DISARMED


async def test_area_of_the_code_is_armed(
    hass: HomeAssistant, limited: ConfigEntry, panel: FakePanel
) -> None:
    """An area of the code is armed as before."""
    await call(hass, limited, "switch", "turn_on", AREA_1_SWITCH)
    assert panel.state.area_modes[0] == c.MODE_AWAY


async def test_zone_outside_the_code_refuses_before_sending(
    hass: HomeAssistant, limited: ConfigEntry, panel: FakePanel
) -> None:
    """Zone 33 (area 9 only) keeps its switch, which sends nothing."""
    before = writes(panel)
    with pytest.raises(NotInUserCodeError):
        await call(hass, limited, "switch", "turn_off", ZONE_33_SWITCH)
    assert writes(panel) == before
    assert panel.state.zone_included[32] is True


async def test_scenarios_get_a_button_only_if_they_change_an_area_of_the_code(
    hass: HomeAssistant, limited: ConfigEntry, panel: FakePanel
) -> None:
    """Scenario 5 gets no button but keeps its sensor; scenario 6 changes
    only area 1."""
    assert not has_entity(hass, limited, SCENARIO_5_BUTTON)
    assert has_entity(hass, limited, SCENARIO_5_ACTIVE)
    await call(hass, limited, "button", "press", SCENARIO_6_BUTTON)
    assert panel.state.area_modes[0] == c.MODE_AWAY
    assert panel.state.area_modes[8] == c.MODE_DISARMED


async def test_arm_area_refuses_areas_outside_the_code(
    hass: HomeAssistant, limited: ConfigEntry, panel: FakePanel
) -> None:
    """arm_area names the areas outside the code and sends nothing."""
    before = writes(panel)
    with pytest.raises(NotInUserCodeError) as err:
        await hass.services.async_call(
            DOMAIN,
            SERVICE_ARM_AREA,
            {"config_entry_id": limited.entry_id, "areas": [1, 9], "mode": "total"},
            blocking=True,
        )
    assert err.value.translation_placeholders["target"] == "Area 9"
    assert writes(panel) == before


async def test_activate_scenario_refuses_a_scenario_outside_the_code(
    hass: HomeAssistant, limited: ConfigEntry, panel: FakePanel
) -> None:
    """Scenario 5 is refused before sending, with the failure event."""
    failed = collect(hass, FAILED_EVENT)
    before = writes(panel)
    with pytest.raises(NotInUserCodeError):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_ACTIVATE_SCENARIO,
            {"config_entry_id": limited.entry_id, "scenario": 5},
            blocking=True,
        )
    await hass.async_block_till_done()
    assert writes(panel) == before
    assert failed[0]["reason"] == "not_in_user_code"
    assert failed[0]["panel_result"] is None


async def test_alarm_reset_resets_only_the_areas_of_the_code(
    hass: HomeAssistant, limited: ConfigEntry, panel: FakePanel
) -> None:
    """Memories in areas 2 and 9: area 2 is reset, area 9 is left, no error."""
    panel.state.area_alarm_memory = 1 << 1 | 1 << 8
    await refresh(hass, limited)
    await hass.services.async_call(
        DOMAIN,
        SERVICE_ALARM_RESET,
        {"entity_id": entity_id_for(hass, limited, ALARM_PANEL)},
        blocking=True,
    )
    assert panel.state.area_alarm_memory == 1 << 8


async def test_no_check_while_the_pin_matches_no_code(
    hass: HomeAssistant, limited: ConfigEntry, panel: FakePanel
) -> None:
    """Without a user code nothing is checked: the panel answers."""
    hass.data[DOMAIN][limited.entry_id][DATA_PANEL].user_code = None
    with pytest.raises(CommandRefusedError):
        await call(hass, limited, "switch", "turn_on", AREA_9_SWITCH)


async def test_master_code_operates_every_area(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel
) -> None:
    """With the master code (every area) nothing changes."""
    await call(hass, entry, "switch", "turn_on", ("switch", "_area_switch_9"))
    assert panel.state.area_modes[8] == c.MODE_AWAY


# ------------------------------------------------------------------- setup


async def items_step(hass: HomeAssistant, panel: FakePanel, pin: str) -> dict:
    """The setup flow up to its items step."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "smartlan_si"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"host": panel.host, "port": panel.port, "pin": pin, "panel_name": "Home"},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "items"
    return result


def suggested(result: dict, key: str) -> list[int]:
    """The numbers ticked for one kind in the items step."""
    field, _selector = items_field(result, key)
    return sorted(int(value) for value in field.description["suggested_value"])


async def test_setup_ticks_only_what_the_code_may_operate(
    hass: HomeAssistant, panel: FakePanel
) -> None:
    """Areas 1-7, the zones sharing one, the scenarios changing one."""
    outside_the_code(panel)
    result = await items_step(hass, panel, LIMITED_PIN)
    assert result["description_placeholders"]["user_areas"] == ", ".join(
        f"Area {area}" for area in range(1, 8)
    )
    assert set(suggested(result, "areas")) <= set(range(1, 8))
    assert 33 not in suggested(result, "zones")
    assert 1 in suggested(result, "zones")
    assert 5 not in suggested(result, "scenarios")
    assert 6 in suggested(result, "scenarios")
    # Every item stays listed, for its sensors
    _field, selector = items_field(result, "areas")
    assert [option["value"] for option in selector.config["options"]] == [
        str(area) for area in range(1, 11)
    ]
    hass.config_entries.flow.async_abort(result["flow_id"])


async def test_options_offer_only_what_the_code_may_operate(
    hass: HomeAssistant, limited: ConfigEntry
) -> None:
    """Area switch modes list areas 1-7; scenario 5 cannot be mapped."""
    result = await open_options(hass, limited, "area_switches")
    assert [str(key) for key in result["data_schema"].schema] == [
        f"{area} - Area {area}" for area in range(1, 8)
    ]
    result = await open_options(hass, limited, "general")
    choices = result["data_schema"].schema
    mapping = next(
        validator
        for key, validator in choices.items()
        if str(key) == "scenario_arm_home"
    )
    assert "4" not in mapping.container  # scenario 5, 0-based
    assert "5" in mapping.container
