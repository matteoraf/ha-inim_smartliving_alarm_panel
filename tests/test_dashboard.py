"""The dashboard: the websocket command, the module and how it is loaded."""

from collections.abc import AsyncGenerator
import json
from pathlib import Path
from typing import Any

from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.loader import async_get_integration
import pytest
from pytest_homeassistant_custom_component.typing import (
    ClientSessionGenerator,
    WebSocketGenerator,
)

from custom_components.inim_smartliving_alarm import frontend
from custom_components.inim_smartliving_alarm.const import DOMAIN
from custom_components.inim_smartliving_alarm.websocket_api import (
    panel_device_id,
    ws_dashboard,
)

from .conftest import StaticPaths, add_entry, items_form
from .fake_panel import FakePanel, panel_demo
from .test_config_flow import open_options
from .test_user_code_permissions import LIMITED_PIN, outside_the_code

pytestmark = pytest.mark.usefixtures("socket_enabled")

COMMAND = {"type": f"{DOMAIN}/dashboard"}
MANIFEST = Path(frontend.__file__).parent / "manifest.json"


@pytest.fixture
async def demo_panel(socket_enabled: None) -> AsyncGenerator[FakePanel]:
    """The documentation's demo panel: names, outputs and thermostats."""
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


async def dashboard(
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
    reply = await dashboard(hass, hass_ws_client, **fields)
    assert reply["success"], reply
    return reply["result"]["panels"]


def entity_id(hass: HomeAssistant, entry: ConfigEntry, platform: str, suffix: str):
    """The entity ID of one of the entry's entities, by unique ID suffix."""
    return er.async_get(hass).async_get_entity_id(
        platform, DOMAIN, f"{entry.entry_id}_{suffix}"
    )


# ------------------------------------------------------------- the command


@pytest.mark.real_http
async def test_one_panel(
    hass: HomeAssistant, home: ConfigEntry, hass_ws_client: WebSocketGenerator
) -> None:
    """A panel's entities, grouped as the dashboard shows them."""
    [panel] = await panels(hass, hass_ws_client)
    device_id = panel_device_id(hass, home)

    assert panel["entry_id"] == home.entry_id
    assert panel["device_id"] == device_id
    assert dr.async_get(hass).async_get(device_id).name == "Home"
    assert panel["title"] == "Home"
    assert panel["alarm_panel"] == "alarm_control_panel.home"
    assert panel["active_scenario"] == "sensor.home_active_scenario"
    assert panel["supply_voltage"] == "sensor.home_supply_voltage"
    assert panel["fault"] == "binary_sensor.home_fault"
    assert "binary_sensor.home_mains_failure" in panel["faults"]
    assert panel["event_log"] == "sensor.home_event_log"
    assert panel["commands"] == {
        "stop_sirens": "button.home_stop_sirens",
        "clear_call_queue": "button.home_clear_call_queue",
    }

    assert [(s["number"], s["label"]) for s in panel["scenarios"]] == [
        (1, "Away"),
        (2, "Night"),
        (3, "Disarm"),
        (4, "Garage only"),
        (5, "Holiday"),
        (6, "Office closed"),
    ]
    night = panel["scenarios"][1]
    assert night["button"] == "button.home_scenario_1"
    assert night["active"] == "binary_sensor.home_scenario_1_active"
    assert night["actions"]["1"] == "partial"
    assert night["actions"]["2"] == "disarm"

    assert [(a["number"], a["label"]) for a in panel["areas"]] == [
        (1, "Ground floor"),
        (2, "First floor"),
        (3, "Garage"),
        (4, "Garden"),
        (5, "Office"),
    ]
    assert panel["areas"][0] == {
        "number": 1,
        "label": "Ground floor",
        "select": "select.home_area_1_arming_mode",
        "switch": "switch.home_area_1",
        "alarm": "binary_sensor.home_area_1_alarm",
        "tamper": "binary_sensor.home_area_1_tamper",
        "alarm_memory": "binary_sensor.home_area_1_triggered",
        "operable": True,
    }

    groups = {group["area"]: group for group in panel["zone_groups"]}
    assert [group["area"] for group in panel["zone_groups"]] == [1, 2, 3, 4, 5]
    # The second zone of the double terminal (54) is with its area
    assert [zone["number"] for zone in groups[1]["zones"]] == [1, 2, 3, 4, 12, 54]
    assert groups[1]["label"] == "Ground floor"
    assert groups[1]["zones"][0] == {
        "number": 1,
        "label": "Front door",
        "sensor": "binary_sensor.home_zone_1",
        "included": "switch.home_zone_1",
        "tamper": "binary_sensor.home_zone_1_tamper",
        "alarm_memory": "binary_sensor.home_zone_1_triggered",
    }

    assert [
        (o["number"], o["label"], o["dimmer"], o["entity"].split(".")[0])
        for o in panel["outputs"]
    ] == [
        (21, "Garden lights", False, "switch"),
        (22, "Gate", False, "switch"),
        (23, "Porch light", True, "light"),
    ]
    assert panel["thermostats"] == [
        {
            "keypad": 1,
            "label": "Hall keypad",
            "entity": entity_id(hass, home, "climate", "thermostat_1"),
        }
    ]


@pytest.mark.real_http
async def test_zone_facts_and_event_groups(
    hass: HomeAssistant, home: ConfigEntry, hass_ws_client: WebSocketGenerator
) -> None:
    """Every zone on the panel with what the alarm cards tell of it, and the
    group of each event code."""
    [panel] = await panels(hass, hass_ws_client)
    zones = panel["zones"]
    assert list(zones) == [str(n) for n in (*range(1, 13), 54)]
    assert zones["1"] == {
        "label": "Front door",
        "areas": [1],
        "delayed": True,
        "unbypassable": False,
        "operable": True,
    }
    assert [n for n, zone in zones.items() if zone["delayed"]] == ["1", "8", "11"]
    assert [n for n, zone in zones.items() if zone["unbypassable"]] == ["12"]
    groups = panel["event_groups"]
    assert groups["0"] == "alarms"  # zone alarm
    assert groups["5"] == "bypass"  # zone bypassed
    assert "27" not in groups  # an event that is only listed


@pytest.mark.real_http
async def test_outside_the_user_code(
    hass: HomeAssistant, panel: FakePanel, hass_ws_client: WebSocketGenerator
) -> None:
    """Areas and zones the PIN's user code may not operate say so."""
    outside_the_code(panel)
    await add_entry(hass, panel, pin=LIMITED_PIN)
    [reply] = await panels(hass, hass_ws_client)
    operable = {area["number"]: area["operable"] for area in reply["areas"]}
    assert operable[1] is True
    assert operable[9] is False
    assert reply["zones"]["33"]["operable"] is False
    assert reply["zones"]["1"]["operable"] is True


@pytest.mark.real_http
async def test_default_labels_are_left_empty(
    hass: HomeAssistant, panel: FakePanel, hass_ws_client: WebSocketGenerator
) -> None:
    """Items without a name of their own on the panel get an empty label:
    the dashboard names them in the user's language."""
    await add_entry(hass, panel)
    [reply] = await panels(hass, hass_ws_client)
    assert {area["label"] for area in reply["areas"]} == {""}
    assert {s["label"] for s in reply["scenarios"]} == {""}
    assert reply["outputs"] == []
    assert reply["thermostats"] == []


@pytest.mark.real_http
async def test_two_panels(
    hass: HomeAssistant,
    home: ConfigEntry,
    panel: FakePanel,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Every loaded panel, or the one asked for by its entry or device."""
    other = await add_entry(hass, panel, name="Office")

    both = await panels(hass, hass_ws_client)
    assert [p["title"] for p in both] == ["Home", "Office"]

    [only] = await panels(hass, hass_ws_client, entry_id=other.entry_id)
    assert only["entry_id"] == other.entry_id

    device_id = panel_device_id(hass, home)
    [by_device] = await panels(hass, hass_ws_client, device_id=device_id)
    assert by_device["entry_id"] == home.entry_id

    # A panel that is not loaded is left out
    assert await hass.config_entries.async_unload(other.entry_id)
    assert [p["title"] for p in await panels(hass, hass_ws_client)] == ["Home"]
    assert await panels(hass, hass_ws_client, entry_id=other.entry_id) == []


@pytest.mark.real_http
@pytest.mark.parametrize(
    "fields",
    [{"entry_id": "not_a_panel"}, {"device_id": "not_a_device"}],
)
async def test_unknown_panel(
    hass: HomeAssistant,
    home: ConfigEntry,
    hass_ws_client: WebSocketGenerator,
    fields: dict[str, str],
) -> None:
    """A panel that is not set up is an error."""
    reply = await dashboard(hass, hass_ws_client, **fields)
    assert not reply["success"]
    assert reply["error"]["code"] == "not_found"


@pytest.mark.real_http
async def test_another_integrations_device(
    hass: HomeAssistant, home: ConfigEntry, hass_ws_client: WebSocketGenerator
) -> None:
    """A device of another integration is not a panel."""
    other = ConfigEntry(
        data={},
        discovery_keys={},
        domain="demo",
        minor_version=1,
        options={},
        source="user",
        subentries_data=None,
        title="Other",
        unique_id=None,
        version=1,
    )
    await hass.config_entries.async_add(other)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=other.entry_id, identifiers={("demo", "1")}
    )
    reply = await dashboard(hass, hass_ws_client, device_id=device.id)
    assert reply["error"]["code"] == "not_found"


@pytest.mark.real_http
async def test_renamed_and_disabled_entities(
    hass: HomeAssistant, home: ConfigEntry, hass_ws_client: WebSocketGenerator
) -> None:
    """Renamed entity IDs are followed; disabled entities are left out, and an
    item with none of its entities enabled too."""
    registry = er.async_get(hass)
    registry.async_update_entity(
        "binary_sensor.home_zone_1", new_entity_id="binary_sensor.front_door"
    )
    registry.async_update_entity(
        "select.home_area_2_arming_mode", disabled_by=er.RegistryEntryDisabler.USER
    )
    # Every entity of area 5 (Office): its zone 11 goes to the other zones
    for area_entity in (
        "switch.home_area_5",
        "select.home_area_5_arming_mode",
        "binary_sensor.home_area_5_alarm",
        "binary_sensor.home_area_5_tamper",
        "binary_sensor.home_area_5_triggered",
    ):
        registry.async_update_entity(
            area_entity, disabled_by=er.RegistryEntryDisabler.USER
        )
    # Both entities of zone 2: the zone is left out
    for zone_entity in ("binary_sensor.home_zone_2", "switch.home_zone_2"):
        registry.async_update_entity(
            zone_entity, disabled_by=er.RegistryEntryDisabler.USER
        )
    registry.async_update_entity(
        "button.home_scenario_3", disabled_by=er.RegistryEntryDisabler.USER
    )
    # Its active sensor only: the scenario keeps its button
    registry.async_update_entity(
        "binary_sensor.home_scenario_1_active",
        disabled_by=er.RegistryEntryDisabler.USER,
    )
    await hass.async_block_till_done()

    [panel] = await panels(hass, hass_ws_client)
    groups = {group["area"]: group for group in panel["zone_groups"]}
    assert groups[1]["zones"][0]["sensor"] == "binary_sensor.front_door"
    assert [zone["number"] for zone in groups[1]["zones"]] == [1, 3, 4, 12, 54]
    area_2 = panel["areas"][1]
    assert area_2["select"] is None
    assert area_2["switch"] == "switch.home_area_2"
    assert [area["number"] for area in panel["areas"]] == [1, 2, 3, 4]
    assert [group["area"] for group in panel["zone_groups"]] == [1, 2, 3, 4, None]
    assert groups[None]["label"] == ""
    assert [zone["number"] for zone in groups[None]["zones"]] == [11]
    assert [s["number"] for s in panel["scenarios"]] == [1, 2, 3, 5, 6]
    night = panel["scenarios"][1]
    assert night["button"] == "button.home_scenario_1"
    assert night["active"] is None


@pytest.mark.real_http
async def test_sections_with_nothing(
    hass: HomeAssistant, panel: FakePanel, hass_ws_client: WebSocketGenerator
) -> None:
    """Kinds of items with nothing imported come as empty lists."""
    entry = await add_entry(hass, panel)
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "areas": [], "zones": [], "scenarios": []}
    )
    await hass.async_block_till_done()  # the entry reloads without them
    [reply] = await panels(hass, hass_ws_client)
    assert reply["areas"] == []
    assert reply["zone_groups"] == []
    assert reply["scenarios"] == []
    assert reply["outputs"] == []
    assert reply["thermostats"] == []
    # What every panel has is still there
    assert reply["alarm_panel"] is not None
    assert reply["event_log"] is not None


@pytest.mark.real_http
async def test_no_secret_in_the_reply(
    hass: HomeAssistant, home: ConfigEntry, hass_ws_client: WebSocketGenerator
) -> None:
    """Neither the PIN nor the connection settings are in the reply."""
    reply = await dashboard(hass, hass_ws_client)
    text = json.dumps(reply)
    assert f'"{home.data["pin"]}"' not in text
    assert home.data["host"] not in text

    def keys(value: Any) -> set[str]:
        if isinstance(value, dict):
            return set(value).union(*(keys(item) for item in value.values()))
        if isinstance(value, list):
            return set().union(*(keys(item) for item in value))
        return set()

    assert not keys(reply) & {"pin", "password", "username", "host", "port"}


@pytest.mark.real_http
async def test_any_user_may_call_it(
    hass: HomeAssistant,
    home: ConfigEntry,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_access_token: str,
) -> None:
    """A user who is not an administrator gets the dashboard too."""
    reply = await dashboard(hass, hass_ws_client, token=hass_read_only_access_token)
    assert reply["success"]
    assert [p["title"] for p in reply["result"]["panels"]] == ["Home"]


async def test_no_panel_loaded(
    hass: HomeAssistant, panel: FakePanel, hass_ws_client: WebSocketGenerator
) -> None:
    """With the only panel unloaded the reply has no panel."""
    entry = await add_entry(hass, panel)
    assert await hass.config_entries.async_unload(entry.entry_id)
    # The stand-in HTTP server cannot serve the websocket: call the handler
    sent: list[Any] = []

    class Connection:
        def send_result(self, msg_id: int, result: Any) -> None:
            sent.append(result)

    ws_dashboard(hass, Connection(), {"id": 1, **COMMAND})
    assert sent == [{"panels": []}]


# ------------------------------------------------------------- the module


async def test_module_added_once_with_the_version(
    hass: HomeAssistant, panel: FakePanel, demo_panel: FakePanel
) -> None:
    """The module is added to the frontend once, with the integration's
    version in its URL, and the frontend/ folder is served."""
    await add_entry(hass, panel)
    await add_entry(hass, demo_panel, name="Second")
    await frontend.async_register_frontend(hass)

    version = (await async_get_integration(hass, DOMAIN)).version
    base = f"/{DOMAIN}_frontend"
    assert hass.data[DATA_EXTRA_MODULE_URL].urls == frozenset(
        {
            f"{base}/inim-smartliving.js?v={version}",
            f"{base}/inim-smartliving-cards.js?v={version}",
        }
    )
    assert isinstance(hass.http, StaticPaths)
    [path] = hass.http.paths
    assert path.url_path == base
    assert (Path(path.path) / "inim-smartliving.js").is_file()
    assert (Path(path.path) / "inim-smartliving-cards.js").is_file()


@pytest.mark.real_http
async def test_static_path_serves_the_module(
    hass: HomeAssistant, panel: FakePanel, hass_client: ClientSessionGenerator
) -> None:
    """Home Assistant's HTTP server serves the module."""
    await add_entry(hass, panel)
    client = await hass_client()
    response = await client.get(hass.data[frontend.DATA_MODULE_URL])
    assert response.status == 200
    assert "javascript" in response.headers["Content-Type"]
    text = await response.text()
    assert "ll-strategy-dashboard-" in text
    assert 'STRATEGY = "inim-smartliving"' in text
    response = await client.get(hass.data[frontend.DATA_CARDS_URL])
    assert response.status == 200
    assert "custom:inim-smartliving-alarm-card" in await response.text()


def test_manifest_dependencies() -> None:
    """The frontend, the HTTP server and custom panels are set up before the
    integration."""
    manifest = json.loads(MANIFEST.read_text())
    assert set(manifest["dependencies"]) == {"frontend", "http", "panel_custom"}
