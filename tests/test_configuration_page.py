"""The configuration page: its websocket command, the page in the sidebar and
the decoders it uses."""

from collections.abc import AsyncGenerator
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.frontend import DATA_PANELS
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er, issue_registry as ir
from homeassistant.loader import async_get_integration
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.typing import (
    ClientSessionGenerator,
    WebSocketGenerator,
)

from custom_components.inim_smartliving_alarm import frontend
from custom_components.inim_smartliving_alarm.attribute_values import (
    ARM_MODE_TEXT,
    value_key,
)
from custom_components.inim_smartliving_alarm.config_check import (
    CheckResult,
    CheckTrigger,
    change_words,
)
from custom_components.inim_smartliving_alarm.configuration_page import (
    AREA_OPTIONS,
    BYPASS_REASONS,
    MAPPING_PREFIX,
    NO_BUTTON_REASONS,
    OUTPUT_OPTIONS,
)
from custom_components.inim_smartliving_alarm.const import (
    BOARD_SMARTLAN_G,
    BOARD_SMARTLAN_SI,
    CONF_PASSWORD,
    CONF_USERNAME,
    DATA_COORDINATOR,
    DEFAULT_SLOW_POLLING_INTERVAL,
    DOMAIN,
)
from custom_components.inim_smartliving_alarm.issues import ISSUES, issue_id
from custom_components.inim_smartliving_alarm.polling import PollGroup
from custom_components.inim_smartliving_alarm.private_data import BOARD_FIELDS, ERRORS
from custom_components.inim_smartliving_alarm.protocol.config import (
    ZONE_OPTION_FLAGS,
    Balancing,
    CodeOption,
    CodeType,
    OutputKind,
    OutputRef,
    OutputRefKind,
    SensorKind,
    SlotLocation,
    TerminalBoard,
    ZoneType,
    decode_output_ref,
    decode_peripherals,
    slot_location,
)
from custom_components.inim_smartliving_alarm.protocol.model import (
    SMARTLIVING_505_FW6,
    SMARTLIVING_515_FW6,
    SMARTLIVING_1050_FW6,
    SMARTLIVING_10100_FW6,
)
from custom_components.inim_smartliving_alarm.selection import SCENARIO_MAPPING_KEYS
from custom_components.inim_smartliving_alarm.stored_config import BLOCKS

from .conftest import add_entry, items_form, shows
from .fake_panel import FakePanel, panel_demo
from .test_config_flow import open_options

pytestmark = pytest.mark.usefixtures("socket_enabled")

COMMAND = {"type": f"{DOMAIN}/configuration"}
JS_TESTS = Path(__file__).parent / "js"
# The demo panel's reply and every key the command can return, for the
# JavaScript tests (written again with UPDATE_JS_FIXTURES=1)
DEMO_REPLY = JS_TESTS / "configuration_demo.json"
KEYS = JS_TESTS / "configuration_keys.json"
UPDATE = os.environ.get("UPDATE_JS_FIXTURES") == "1"
# The demo's codes: the PIN used and the other code's
DEMO_PINS = ("1234", "5678")


@pytest.fixture
async def demo_panel(socket_enabled: None) -> AsyncGenerator[FakePanel]:
    """The documentation's demo panel."""
    fake = FakePanel(panel_demo())
    await fake.start()
    yield fake
    await fake.stop()


@pytest.fixture
async def home(hass: HomeAssistant, demo_panel: FakePanel) -> ConfigEntry:
    """The demo panel as "Home", with what the setup proposes, its three
    outputs and the hall keypad's thermostat."""
    entry = await add_entry(
        hass, demo_panel, areas=None, zones=None, scenarios=None, name="Home"
    )
    result = await open_options(hass, entry, "items")
    chosen = {
        "areas": None,
        "zones": None,
        "scenarios": None,
        "outputs": [21, 22, 23],
        "thermostats": [1],
    }
    await hass.config_entries.options.async_configure(
        result["flow_id"], items_form(result, chosen)
    )
    await hass.async_block_till_done()
    return entry


async def configuration(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    token: str | None = None,
    **fields: str,
) -> dict[str, Any]:
    """The command's reply (the whole message: success, result or error)."""
    client = await (
        hass_ws_client(hass) if token is None else hass_ws_client(hass, token)
    )
    await client.send_json_auto_id({**COMMAND, **fields})
    return await client.receive_json()


async def panels(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, **fields: str
) -> list[dict[str, Any]]:
    """The panels of a successful reply."""
    reply = await configuration(hass, hass_ws_client, **fields)
    assert reply["success"], reply
    return reply["result"]["panels"]


def by_number(items: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    return {item["number"]: item for item in items}


# --------------------------------------------------------------- overview


@pytest.mark.real_http
@pytest.mark.configuration_check
async def test_overview(
    hass: HomeAssistant, home: ConfigEntry, hass_ws_client: WebSocketGenerator
) -> None:
    """The panel, the user code, the general options and the integration."""
    [panel] = await panels(hass, hass_ws_client)
    assert panel["entry_id"] == home.entry_id
    assert panel["title"] == "Home"
    assert panel["panel"] == {
        "model": "1050",
        "firmware": "6.07",
        "supported": True,
        "board": BOARD_SMARTLAN_SI,
        "programmed": {
            "areas": 5,
            "zones": 13,
            "scenarios": 6,
            "outputs": 3,
            "fixed_outputs": 3,
        },
        "imported": {
            "areas": 5,
            "zones": 13,
            "scenarios": 6,
            "outputs": 3,
            "thermostats": 1,
        },
        "event_log": {"panel": 1000, "kept": home.options["event_log_size"]},
    }
    assert panel["user_code"] == {
        "number": 1,
        "label": "Master",
        "type": "standard",
        "areas": [1, 2, 3, 4, 5],
        "outputs": [21, 22, 23],
        "timer": None,
        "options": [],
    }
    assert panel["general_options"] == {
        "refuses_arming_with_zones_not_ready": False,
        "output_fault_is_dirty_detector": False,
    }
    integration = panel["integration"]
    assert integration["configuration_check"] is None
    assert integration["panel_clock"] is None
    assert integration["repairs"] == []
    assert integration["polling"] == {
        "intervals": {
            "zones": 1.0,
            "areas": 2.0,
            "inclusion": 30.0,
            "events": 10.0,
            "faults": 60.0,
            "thermostats": 60.0,
        },
        "slow_polling": False,
        "slow_interval": None,
        "slow_polling_until": None,
        "turned_off": False,
    }
    # Planned: the one after the entry was set up again, else the weekly one
    next_check = datetime.fromisoformat(integration["next_check"])
    assert timedelta(0) < next_check - dt_util.now() <= timedelta(days=7)


@pytest.mark.real_http
@pytest.mark.configuration_check
async def test_integration_state(
    hass: HomeAssistant, home: ConfigEntry, hass_ws_client: WebSocketGenerator
) -> None:
    """The last configuration check, a waiting check, the panel clock, slow
    polling and an open repair."""
    coordinator = hass.data[DOMAIN][home.entry_id][DATA_COORDINATOR]
    coordinator.config_check.last = {
        "time": "2026-12-05T06:00:00+01:00",
        "trigger": "weekly",
        "result": "changed",
        "changed": ["names", "zones"],
    }
    coordinator.config_check.trigger(CheckTrigger.PROGRAMMING_ENDED)
    now = dt_util.utcnow()
    coordinator.clock.add(now - timedelta(seconds=30), now - timedelta(seconds=1), now)
    await coordinator.async_set_slow_polling(True)
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id("configuration_changed", home.entry_id),
        is_fixable=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key="configuration_changed",
    )

    [panel] = await panels(hass, hass_ws_client)
    integration = panel["integration"]
    assert integration["configuration_check"] == coordinator.config_check.last
    # The waiting check comes before the weekly one
    waiting = datetime.fromisoformat(integration["next_check"]) - dt_util.now()
    assert timedelta(0) < waiting <= timedelta(seconds=90)
    clock = integration["panel_clock"]
    assert 28 <= clock["offset_s"] <= 31
    assert integration["polling"]["slow_polling"] is True
    assert integration["polling"]["slow_interval"] == DEFAULT_SLOW_POLLING_INTERVAL
    assert [item["issue"] for item in integration["repairs"]] == [
        "configuration_changed"
    ]
    await coordinator.async_set_slow_polling(False)


# ------------------------------------------------------------------- tabs


@pytest.mark.real_http
async def test_areas(
    hass: HomeAssistant, home: ConfigEntry, hass_ws_client: WebSocketGenerator
) -> None:
    """The areas in use: zones, delays, timer and options."""
    [panel] = await panels(hass, hass_ws_client)
    areas = by_number(panel["areas"])
    assert list(areas) == [1, 2, 3, 4, 5]
    ground = areas[1]
    assert ground["label"] == "Ground floor"
    assert ground["zones"] == 6
    assert ground["imported"] is True
    assert ground["entity"] == "select.home_area_1_arming_mode"
    for key in ("exit_time", "entry_time", "pre_arm_warning", "patrol"):
        assert set(ground[key]) == {"value", "unit"}
        assert ground[key]["unit"] in {"s", "min"}
    assert ground["entry_time_2"] is None or set(ground["entry_time_2"]) == {
        "value",
        "unit",
    }
    assert ground["exit_time"] == {"value": 30, "unit": "s"}
    assert ground["entry_time"] == {"value": 20, "unit": "s"}
    assert ground["entry_time_2"] is None
    assert ground["pre_arm_warning"] == {"value": 10, "unit": "min"}
    assert ground["patrol"] == {"value": 0, "unit": "min"}
    assert ground["timer"] is None
    assert ground["options"] == ["reset_alarm_memory_on_arming"]
    assert areas[3]["entry_time_2"] == {"value": 15, "unit": "s"}
    assert areas[3]["options"] == ["clear_call_queue_on_disarm"]
    assert areas[4]["timer"] == {"number": 1, "label": "Evening timer"}
    assert areas[4]["options"] == ["auto_arm_partial"]
    assert [areas[n]["zones"] for n in areas] == [6, 3, 2, 1, 1]


@pytest.mark.real_http
async def test_zones(
    hass: HomeAssistant, home: ConfigEntry, hass_ws_client: WebSocketGenerator
) -> None:
    """Each zone's programming, where it is wired and its entities."""
    [panel] = await panels(hass, hass_ws_client)
    zones = by_number(panel["zones"])
    assert list(zones) == [*range(1, 13), 54]

    front = zones[1]
    assert front["label"] == "Front door"
    assert front["areas"] == [1]
    assert front["type"] == "delayed"
    assert front["balancing"] == "normally_closed"
    assert front["sensor"] == "generic"
    assert front["where"] == {
        "board": "panel",
        "device": None,
        "label": "",
        "terminal": 1,
    }
    assert front["terminal"] == 1
    assert front["second_zone"] is False
    assert front["alarm_cycles"] == 3
    assert front["pulse_duration"] == {"value": 75, "unit": "ms"}
    assert front["shock_sensitivity"] is None
    assert front["pulse_count"] == 1
    assert front["pulse_window"] == {"value": 30, "unit": "s"}
    assert front["options"] == ["chime", "last_exit_zone"]
    assert front["imported"] is True
    assert front["entity"] == "binary_sensor.home_zone_1"
    assert front["shown_as"] == BinarySensorDeviceClass.OPENING
    assert front["bypass"] == {"entity": "switch.home_zone_1", "reason": None}

    # On the bedroom expander and the garage keypad
    assert zones[5]["where"] == {
        "board": "expander",
        "device": 1,
        "label": "Bedroom expander",
        "terminal": 1,
    }
    assert zones[8]["where"] == {
        "board": "keypad",
        "device": 2,
        "label": "Garage keypad",
        "terminal": 1,
    }
    # A shock sensor: its sensitivity, no pulse duration
    shock = zones[7]
    assert shock["sensor"] == "shock"
    assert shock["shock_sensitivity"] == 5
    assert shock["pulse_duration"] is None
    assert shock["shown_as"] == BinarySensorDeviceClass.VIBRATION
    # The double terminal's second zone
    second = zones[54]
    assert second["second_zone"] is True
    assert second["terminal"] == 4
    assert second["where"]["terminal"] == 4
    # Unbypassable: the panel refuses its switch
    smoke = zones[12]
    assert smoke["type"] == "24_hour"
    assert smoke["options"] == ["unbypassable", "fault_zone"]
    assert smoke["bypass"] == {
        "entity": "switch.home_zone_12",
        "reason": "unbypassable",
    }


@pytest.mark.real_http
async def test_zone_bypass_reasons(
    hass: HomeAssistant, home: ConfigEntry, hass_ws_client: WebSocketGenerator
) -> None:
    """Why a zone has no bypass switch: not imported, or switch disabled."""
    er.async_get(hass).async_update_entity(
        "switch.home_zone_2", disabled_by=er.RegistryEntryDisabler.USER
    )
    result = await open_options(hass, home, "items")
    chosen = {
        "areas": None,
        "zones": [n for n in [*range(1, 13), 54] if n != 3],
        "scenarios": None,
        "outputs": [21, 22, 23],
        "thermostats": [1],
    }
    await hass.config_entries.options.async_configure(
        result["flow_id"], items_form(result, chosen)
    )
    await hass.async_block_till_done()

    [panel] = await panels(hass, hass_ws_client)
    zones = by_number(panel["zones"])
    assert zones[2]["bypass"] == {"entity": None, "reason": "disabled"}
    assert zones[3]["imported"] is False
    assert zones[3]["entity"] is None
    assert zones[3]["bypass"] == {"entity": None, "reason": "not_imported"}


@pytest.mark.real_http
async def test_scenarios(
    hass: HomeAssistant, home: ConfigEntry, hass_ws_client: WebSocketGenerator
) -> None:
    """What each scenario does, its button and the modes mapped to it."""
    [panel] = await panels(hass, hass_ws_client)
    scenarios = by_number(panel["scenarios"])
    assert list(scenarios) == [1, 2, 3, 4, 5, 6]
    away = scenarios[1]
    assert away["label"] == "Away"
    assert {away["actions"][str(area)] for area in range(1, 6)} == {"total"}
    assert away["actions"]["6"] == "keep"
    assert away["output"] is None
    assert away["imported"] is True
    assert away["button"] == "button.home_scenario_0"
    assert away["active"] == "binary_sensor.home_scenario_0_active"
    assert away["no_button"] is None
    night = scenarios[2]
    assert [night["actions"][str(a)] for a in range(1, 6)] == [
        "partial",
        "disarm",
        "total",
        "total",
        "keep",
    ]
    # The modes mapped in the options (0-based there)
    assert night["output"] == {"kind": "terminal", "number": 23, "label": "Porch light"}
    assert scenarios[5]["output"] == {"kind": "terminal", "number": 22, "label": "Gate"}
    mapped = {n: s["modes"] for n, s in scenarios.items() if s["modes"]}
    assert mapped == {
        home.options["scenario_arm_away"] + 1: ["arm_away"],
        home.options["scenario_disarm"] + 1: ["disarm"],
    }


@pytest.mark.real_http
async def test_outputs(
    hass: HomeAssistant, home: ConfigEntry, hass_ws_client: WebSocketGenerator
) -> None:
    """Terminal outputs and O1-O3: kind, options and the user code."""
    [panel] = await panels(hass, hass_ws_client)
    outputs = by_number(panel["outputs"])
    assert list(outputs) == [21, 22, 23, 51, 52, 53]
    lights, gate, porch = outputs[21], outputs[22], outputs[23]
    assert lights["label"] == "Garden lights"
    assert lights["kind"] == "on_off"
    assert lights["home_automation"] is True
    assert lights["may_switch"] is True
    assert lights["switchable"] is True
    assert lights["entity"] == "switch.home_garden_lights"
    assert lights["where"]["board"] == "panel"
    assert gate["kind"] == "monostable"
    assert gate["monostable_time"] == {"value": 3, "unit": "s"}
    assert porch["kind"] == "dimmer"
    assert porch["entity"] == "light.home_porch_light"
    assert porch["where"] == {
        "board": "expander",
        "device": 1,
        "label": "Bedroom expander",
        "terminal": 4,
    }
    o1 = outputs[51]
    assert o1["fixed"] == 1
    assert o1["may_switch"] is False
    assert o1["imported"] is False
    assert o1["entity"] is None
    assert o1["where"] is None
    for output in outputs.values():
        assert set(output["options"]) <= set(OUTPUT_OPTIONS)


@pytest.mark.real_http
async def test_devices(
    hass: HomeAssistant, home: ConfigEntry, hass_ws_client: WebSocketGenerator
) -> None:
    """Enabled keypads, readers, expanders and sirens; named keys, timers and
    phone numbers; the GSM and power modules."""
    [panel] = await panels(hass, hass_ws_client)
    devices = panel["devices"]
    assert devices["known"] is True
    assert devices["keypads"] == [
        {
            "number": 1,
            "label": "Hall keypad",
            "thermostat": "climate.home_thermostat_1",
            "thermostat_imported": True,
            "zones": [],
        },
        {
            "number": 2,
            "label": "Garage keypad",
            "thermostat": None,
            "thermostat_imported": False,
            "zones": [8],
        },
    ]
    assert devices["readers"] == [{"number": 1, "label": "Garage reader"}]
    assert devices["keys"] == [
        {"number": 1, "label": "Key 1"},
        {"number": 2, "label": "Key 2"},
    ]
    assert devices["expanders"] == [
        {"number": 1, "label": "Bedroom expander", "zones": [5, 6, 7], "outputs": [23]}
    ]
    assert devices["sirens"] == [{"number": 1, "label": "Main siren"}]
    assert devices["timers"] == [
        {"number": 1, "label": "Evening timer", "areas": [4], "user_code": False}
    ]
    assert devices["phone_numbers"] == []
    assert devices["modules"] == {"gsm": False, "power": False}


@pytest.mark.real_http
async def test_default_fake_panel(
    hass: HomeAssistant, panel: FakePanel, hass_ws_client: WebSocketGenerator
) -> None:
    """A panel with the labels and records of a real 1050: every tab has its
    data, and the keys are the ones the page knows."""
    await add_entry(hass, panel)
    [reply] = await panels(hass, hass_ws_client)
    assert reply["panel"]["model"] == "1050"
    assert reply["user_code"] is not None
    for key in ("areas", "zones", "scenarios", "outputs"):
        assert reply[key], key
    keys = json.loads(KEYS.read_text())
    assert_known_keys(reply, keys)


def assert_known_keys(panel: dict[str, Any], keys: dict[str, list[str]]) -> None:
    """Every key in a panel's reply is one the keys file lists."""
    assert panel["panel"]["board"] in keys["board"]
    if code := panel["user_code"]:
        assert code["type"] in keys["codeType"]
        assert set(code["options"]) <= set(keys["codeOption"])
    for area in panel["areas"]:
        assert set(area.get("options", [])) <= set(keys["areaOption"])
    for zone in panel["zones"]:
        if "type" in zone:
            assert zone["type"] in keys["zoneType"]
            assert zone["balancing"] in keys["balancing"]
            assert zone["sensor"] in keys["sensor"]
            assert set(zone["options"]) <= set(keys["zoneOption"])
        if zone.get("where"):
            assert zone["where"]["board"] in keys["where"]
        if reason := zone["bypass"]["reason"]:
            assert reason in keys["bypass"]
        if zone["shown_as"]:
            assert zone["shown_as"] in keys["deviceClass"]
    for scenario in panel["scenarios"]:
        assert set(scenario["actions"].values()) <= set(keys["action"])
        if scenario["no_button"]:
            assert scenario["no_button"] in keys["noButton"]
        assert set(scenario["modes"]) <= set(keys["mode"])
    for output in panel["outputs"]:
        assert output["kind"] in keys["outputKind"]
        assert set(output["options"]) <= set(keys["outputOption"])
    for repair in panel["integration"]["repairs"]:
        assert repair["issue"] in keys["issue"]
    if polling := panel["integration"]["polling"]:
        assert set(polling["intervals"]) <= set(keys["pollGroup"])


# ---------------------------------------------------- which panels, who


@pytest.mark.real_http
async def test_two_panels(
    hass: HomeAssistant,
    home: ConfigEntry,
    panel: FakePanel,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Every loaded panel, or the one asked for by its entry."""
    other = await add_entry(hass, panel, name="Office")
    assert [p["title"] for p in await panels(hass, hass_ws_client)] == [
        "Home",
        "Office",
    ]
    [only] = await panels(hass, hass_ws_client, entry_id=other.entry_id)
    assert only["entry_id"] == other.entry_id

    assert await hass.config_entries.async_unload(other.entry_id)
    assert [p["title"] for p in await panels(hass, hass_ws_client)] == ["Home"]


@pytest.mark.real_http
async def test_unknown_panel(
    hass: HomeAssistant, home: ConfigEntry, hass_ws_client: WebSocketGenerator
) -> None:
    """A panel that is not set up is an error."""
    reply = await configuration(hass, hass_ws_client, entry_id="not_a_panel")
    assert not reply["success"]
    assert reply["error"]["code"] == "not_found"


@pytest.mark.real_http
async def test_admins_only(
    hass: HomeAssistant,
    home: ConfigEntry,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_access_token: str,
) -> None:
    """A user who is not an admin is refused."""
    reply = await configuration(hass, hass_ws_client, token=hass_read_only_access_token)
    assert not reply["success"]
    assert reply["error"]["code"] == "unauthorized"


@pytest.mark.real_http
async def test_no_secret_in_the_reply(
    hass: HomeAssistant, home: ConfigEntry, hass_ws_client: WebSocketGenerator
) -> None:
    """No PIN, no board credential and no phone number in the reply: phone
    numbers are given by name only."""
    hass.config_entries.async_update_entry(
        home,
        data={
            **home.data,
            CONF_USERNAME: "board-user-x7",
            CONF_PASSWORD: "board-secret-q9",
        },
    )
    await hass.async_block_till_done()
    [panel] = await panels(hass, hass_ws_client)
    text = json.dumps(panel)
    for pin in DEMO_PINS:  # the reply also holds random IDs
        assert not shows(pin, text), pin
    for secret in ("board-user-x7", "board-secret-q9"):
        assert secret not in text
    for phone in panel["devices"]["phone_numbers"]:
        assert set(phone) == {"number", "label"}


@pytest.mark.parametrize(
    ("text", "found"),
    [
        (json.dumps({"pin": "1234"}), True),
        (json.dumps({"pin": 1234}), True),
        (json.dumps({"error": "PIN 1234 refused"}), True),
        ("1234", True),
        (json.dumps({"id": "a1234b"}), False),
        (json.dumps({"entry_id": "01M9R31234QD"}), False),
        (json.dumps({"device": "4044193df6fe1234a86000c8bbf076eb"}), False),
        (json.dumps({"port": 41234}), False),
        (json.dumps({"pin": "12345"}), False),
    ],
)
def test_a_pin_is_found_as_a_value_of_its_own(text: str, found: bool) -> None:
    """A PIN on its own or in a sentence is found; inside a longer ID or
    number it is not."""
    assert shows("1234", text) is found


@pytest.mark.real_http
async def test_no_panel_loaded(
    hass: HomeAssistant, home: ConfigEntry, hass_ws_client: WebSocketGenerator
) -> None:
    """With the only panel unloaded the reply lists none."""
    assert await hass.config_entries.async_unload(home.entry_id)
    assert await panels(hass, hass_ws_client) == []


# ----------------------------------------------------------- the page


def page(hass: HomeAssistant) -> Any:
    return hass.data.get(DATA_PANELS, {}).get(frontend.PAGE_URL_PATH)


async def test_page_added_for_admins_and_removed_with_the_last_panel(
    hass: HomeAssistant, demo_panel: FakePanel, panel: FakePanel
) -> None:
    """The page is added once when a panel loads, for admins only, with the
    integration's version in its module URL, and removed when the last
    panel unloads."""
    assert page(hass) is None
    first = await add_entry(hass, demo_panel, name="Home")
    added = page(hass)
    assert added is not None
    integration = await async_get_integration(hass, DOMAIN)
    assert added.require_admin is True
    assert added.sidebar_title == "Inim SmartLiving"
    assert added.sidebar_icon == "mdi:shield-home"
    assert added.component_name == "custom"
    custom = added.config["_panel_custom"]
    assert custom["name"] == "inim-smartliving-panel"
    assert custom["embed_iframe"] is False
    assert custom["module_url"] == (
        "/inim_smartliving_alarm_frontend/"
        f"inim-smartliving-panel.js?v={integration.version}"
    )

    second = await add_entry(hass, panel, name="Office")
    assert page(hass) is added  # not added twice

    assert await hass.config_entries.async_unload(first.entry_id)
    assert page(hass) is added  # Office is still loaded
    assert await hass.config_entries.async_unload(second.entry_id)
    assert page(hass) is None

    # Added again when a panel loads again
    assert await hass.config_entries.async_setup(first.entry_id)
    await hass.async_block_till_done()
    assert page(hass) is not None


@pytest.mark.real_http
async def test_page_module_is_served(
    hass: HomeAssistant, home: ConfigEntry, hass_client: ClientSessionGenerator
) -> None:
    """The page's module is served from the frontend folder."""
    client = await hass_client()
    url = page(hass).config["_panel_custom"]["module_url"]
    response = await client.get(url)
    assert response.status == 200
    assert "javascript" in response.headers["Content-Type"]
    text = await response.text()
    assert 'ELEMENT = "inim-smartliving-panel"' in text
    assert 'WS_TYPE = "inim_smartliving_alarm/configuration"' in text


# ------------------------------------------------- fixtures for the page


def all_keys() -> dict[str, list[str]]:
    """Every key the command can return, by the group of words the page has
    for them."""
    return {
        "board": [BOARD_SMARTLAN_SI, BOARD_SMARTLAN_G],
        "codeType": [member.name.lower() for member in CodeType],
        "codeOption": [str(member.name).lower() for member in CodeOption],
        "areaOption": list(AREA_OPTIONS),
        "zoneType": [value_key(member) for member in ZoneType],
        "balancing": [value_key(member) for member in Balancing],
        "sensor": [member.value for member in SensorKind],
        "zoneOption": list(ZONE_OPTION_FLAGS),
        "where": [member.value for member in TerminalBoard],
        "bypass": list(BYPASS_REASONS),
        "action": [*ARM_MODE_TEXT.values(), "unknown"],
        "noButton": list(NO_BUTTON_REASONS),
        "mode": [key.removeprefix(MAPPING_PREFIX) for key in SCENARIO_MAPPING_KEYS],
        "outputKind": [member.value for member in OutputKind],
        "outputOption": list(OUTPUT_OPTIONS),
        "checkResult": [member.value for member in CheckResult],
        "checkTrigger": [member.value for member in CheckTrigger],
        "change": change_words(BLOCKS),
        "pollGroup": [member.value for member in PollGroup],
        "issue": list(ISSUES),
        "deviceClass": [member.value for member in BinarySensorDeviceClass],
        "boardField": list(BOARD_FIELDS),
        "privateError": list(ERRORS),
    }


def check_fixture(path: Path, data: Any) -> None:
    """The file holds this data; written again with UPDATE_JS_FIXTURES=1."""
    text = json.dumps(data, indent=1, ensure_ascii=False) + "\n"
    if UPDATE:
        path.write_text(text)
    assert json.loads(path.read_text()) == data, (
        f"{path.name} is out of date: run the tests with UPDATE_JS_FIXTURES=1"
    )


def test_keys_file_is_current() -> None:
    """The JavaScript tests check the page's words for these keys.

    Device classes are those of every supported Home Assistant version:
    the file lists at least the installed version's.
    """
    keys = all_keys()
    stored = json.loads(KEYS.read_text())
    classes = keys["deviceClass"]
    keys["deviceClass"] = [
        *stored.get("deviceClass", []),
        *(value for value in classes if value not in stored.get("deviceClass", [])),
    ]
    check_fixture(KEYS, keys)


@pytest.mark.real_http
async def test_demo_reply_file_is_current(
    hass: HomeAssistant, home: ConfigEntry, hass_ws_client: WebSocketGenerator
) -> None:
    """The JavaScript tests use the demo panel's reply as it is."""
    [panel] = await panels(hass, hass_ws_client)
    panel |= {"entry_id": "demo_entry", "device_id": "demo_device"}
    # Times that change from run to run
    panel["integration"]["next_check"] = "2026-12-12T18:20:00+01:00"
    assert_known_keys(panel, all_keys())
    check_fixture(DEMO_REPLY, {"panels": [panel]})


# ---------------------------------------------------------------- decoders


@pytest.mark.parametrize(
    ("model", "slot", "location"),
    [
        (SMARTLIVING_1050_FW6, 0, SlotLocation(TerminalBoard.PANEL, None, 1)),
        (SMARTLIVING_1050_FW6, 9, SlotLocation(TerminalBoard.PANEL, None, 10)),
        (SMARTLIVING_1050_FW6, 10, SlotLocation(TerminalBoard.EXPANDER, 1, 1)),
        (SMARTLIVING_1050_FW6, 109, SlotLocation(TerminalBoard.EXPANDER, 20, 5)),
        (SMARTLIVING_1050_FW6, 110, SlotLocation(TerminalBoard.KEYPAD, 1, 1)),
        (SMARTLIVING_1050_FW6, 129, SlotLocation(TerminalBoard.KEYPAD, 10, 2)),
        (SMARTLIVING_1050_FW6, 130, None),
        (SMARTLIVING_505_FW6, 29, SlotLocation(TerminalBoard.EXPANDER, 4, 5)),
        (SMARTLIVING_505_FW6, 30, SlotLocation(TerminalBoard.KEYPAD, 1, 1)),
        (SMARTLIVING_505_FW6, 39, SlotLocation(TerminalBoard.KEYPAD, 5, 2)),
        (SMARTLIVING_515_FW6, 59, SlotLocation(TerminalBoard.EXPANDER, 10, 5)),
        (SMARTLIVING_515_FW6, 60, SlotLocation(TerminalBoard.KEYPAD, 1, 1)),
        (SMARTLIVING_10100_FW6, 209, SlotLocation(TerminalBoard.EXPANDER, 40, 5)),
        (SMARTLIVING_10100_FW6, 239, SlotLocation(TerminalBoard.KEYPAD, 15, 2)),
        (SMARTLIVING_10100_FW6, -1, None),
    ],
)
def test_slot_location(model: Any, slot: int, location: SlotLocation | None) -> None:
    """Panel board T1-T10, then five slots per expander, two per keypad."""
    assert slot_location(slot, model) == location


@pytest.mark.parametrize(
    "model",
    [
        SMARTLIVING_505_FW6,
        SMARTLIVING_515_FW6,
        SMARTLIVING_1050_FW6,
        SMARTLIVING_10100_FW6,
    ],
)
def test_every_slot_has_a_location(model: Any) -> None:
    """The three parts fill the model's slots exactly."""
    assert all(slot_location(slot, model) for slot in range(model.physical_slots))
    assert slot_location(model.physical_slots, model) is None


@pytest.mark.parametrize(
    ("value", "ref"),
    [
        (0, None),
        (1, OutputRef(OutputRefKind.TERMINAL, 1)),
        (50, OutputRef(OutputRefKind.TERMINAL, 50)),
        (51, OutputRef(OutputRefKind.FIXED, 51)),
        (53, OutputRef(OutputRefKind.FIXED, 53)),
        (54, None),
        (130, OutputRef(OutputRefKind.SIREN, None)),
        (0xF0, OutputRef(OutputRefKind.SIREN, None)),
    ],
)
def test_output_ref(value: int, ref: OutputRef | None) -> None:
    """An output field of the programming on the 1050 (L = 50, F = 130)."""
    assert decode_output_ref(value, SMARTLIVING_1050_FW6) == ref


def test_gsm_and_power_modules() -> None:
    """Bit 0 of the GSM and power module bytes of the enabled devices."""
    data = bytearray(SMARTLIVING_1050_FW6.peripherals_length)
    assert not decode_peripherals(bytes(data), SMARTLIVING_1050_FW6).gsm_module
    data[0x0E] = 0x01
    found = decode_peripherals(bytes(data), SMARTLIVING_1050_FW6)
    assert found.gsm_module is True
    assert found.power_module is False
    data[0x12] = 0x01
    assert decode_peripherals(bytes(data), SMARTLIVING_1050_FW6).power_module is True
