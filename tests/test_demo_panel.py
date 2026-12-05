"""The demo panel the documentation's screenshots are taken from."""

from pathlib import Path
import sys

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest

from custom_components.inim_smartliving_alarm.const import DOMAIN
from custom_components.inim_smartliving_alarm.protocol.status import (
    Fault,
    decode_faults,
)

from .conftest import add_entry, offered, proposed
from .fake_panel import FakePanel, captures, const as c, panel_1050, panel_demo
from .fake_panel.state import DEMO_NAMES_IT
from .test_config_flow import si_input

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from docs_demo_panel import FAULTS, Console  # noqa: E402

PLACEHOLDER = ("Area ", "Zone ", "User ", "Scenario ", "Key ", "Utente ", "Chiave ")


def names(labels: dict[int, list[str]]) -> set[str]:
    return {name for values in labels.values() for name in values if name}


@pytest.mark.parametrize("language", ["en", "it"])
def test_no_names_from_captures(language: str) -> None:
    """The demo shares no name or record with the panel the captures come from."""
    demo = panel_demo(language)
    shared = names(demo.labels) & names(panel_1050().labels)
    assert {name for name in shared if not name.startswith(PLACEHOLDER)} == {"Master"}
    assert demo.serial_number == "0000000000000001"
    assert captures.CODE_RECORD_0_REPLY[:-1] not in demo.code_records
    assert captures.CODE_RECORD_1_REPLY[:-1] not in demo.code_records
    assert bytes(demo.physical_map) != captures.PHYSICAL_MAP_REPLY[:-1]
    assert all(event is None or not event.agent_text for event in demo.events)


@pytest.mark.parametrize("language", ["en", "it"])
def test_names_fit_the_panel(language: str) -> None:
    """Every name fits the panel's 16 characters, so none is cut on screen."""
    labels = panel_demo(language).labels
    assert all(len(name) <= c.LABEL_LENGTH for name in names(labels))


def test_the_italian_demo_is_the_same_panel() -> None:
    """The Italian screenshots show the same panel: only the names differ,
    and every name is translated."""
    english, italian = panel_demo(), panel_demo("it")
    assert italian.labels.keys() == english.labels.keys()
    for block, values in english.labels.items():
        assert [bool(name) for name in italian.labels[block]] == [
            bool(name) for name in values
        ]
    english.labels = italian.labels
    assert italian == english
    translated = {name for name in names(panel_demo("it").labels)}
    assert not translated & (set(DEMO_NAMES_IT) - set(DEMO_NAMES_IT.values()))


async def test_what_the_setup_offers(hass: HomeAssistant, socket_enabled) -> None:
    """The items step proposes the five areas, every zone, six scenarios and
    both keypads' thermostats."""
    fake = FakePanel(panel_demo())
    await fake.start()
    try:
        result = await hass.config_entries.flow.async_init(
            "inim_smartliving_alarm", context={"source": "user"}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"next_step_id": "smartlan_si"}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], si_input(fake)
        )
        assert result["step_id"] == "items"
        assert proposed(result, "areas") == [1, 2, 3, 4, 5]
        assert proposed(result, "zones") == [*range(1, 13), 54]
        assert offered(result, "zones") == [*range(1, 13), 54]
        assert proposed(result, "scenarios") == [1, 2, 3, 4, 5, 6]
        assert offered(result, "outputs") == proposed(result, "outputs") == [21, 22, 23]
        assert offered(result, "thermostats") == proposed(result, "thermostats")
        assert proposed(result, "thermostats") == [1, 2]
        assert result["description_placeholders"]["expanders"] == "Bedroom expander"
    finally:
        await fake.stop()


async def test_entities(hass: HomeAssistant, socket_enabled) -> None:
    """The entities the screenshots show, with the values the pages describe."""
    fake = FakePanel(panel_demo())
    await fake.start()
    try:
        entry = await add_entry(hass, fake, areas=None, zones=None, scenarios=None)
        registry = er.async_get(hass)

        def state(platform: str, kind: str):
            entity_id = registry.async_get_entity_id(
                platform, DOMAIN, f"{entry.entry_id}_{kind}"
            )
            return hass.states.get(entity_id)

        second = state("binary_sensor", "zone_54")
        assert second.attributes["balancing"] == "double_zone"
        assert second.attributes["second_zone"] is True
        shock = state("binary_sensor", "zone_7")
        assert shock.attributes["sensor_kind"] == "shock"
        assert shock.attributes["device_class"] == "vibration"
        log = state("sensor", "event_log")
        assert log.attributes["event_log_count_current"] == 3
        assert await hass.config_entries.async_unload(entry.entry_id)
    finally:
        await fake.stop()


def test_console_faults() -> None:
    """The console sets each fault the integration shows, and clears it."""
    console = Console(FakePanel(panel_demo()))
    assert set(FAULTS) == {fault.value for fault in Fault}
    for fault in Fault:
        assert console.run(f"fault {fault} on") == f"{fault}: on"
        assert decode_faults(console.state.faults + bytes(2)).active == {fault}
        assert f"faults: {fault}" in console.run("status")
        assert console.run(f"fault {fault} off") == f"{fault}: off"
    console.run("fault mains_failure on")
    console.run("fault keypad_fault on")
    faults = decode_faults(console.state.faults + bytes(2))
    assert faults.active == {Fault.MAINS_FAILURE, Fault.KEYPAD_FAULT}
    assert faults.supply_voltage == 13.8  # the voltage is kept
    assert "faults: mains_failure, keypad_fault" in console.run("status")
    assert console.run("fault unknown on").startswith("commands:")
