"""The panel's faults, its own tamper, the installer flag and the supply
voltage: read with the faults register, shown as entities."""

from unittest.mock import patch

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNAVAILABLE, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest

from custom_components.inim_smartliving_alarm.api import SmartLivingPanel
from custom_components.inim_smartliving_alarm.binary_sensor import FAULT_SENSORS
from custom_components.inim_smartliving_alarm.const import DOMAIN
from custom_components.inim_smartliving_alarm.protocol.status import Fault

from .conftest import add_entry
from .fake_panel import FakePanel
from .test_config_flow import unload_all
from .test_init_baseline import entity_id_for, refresh
from .test_model_profiles import entry_for, stored_configuration
from .test_polling import FakeTime, advance, clock  # noqa: F401  (a fixture)

pytestmark = pytest.mark.usefixtures("socket_enabled")

FAULT = ("binary_sensor", "_fault")
MAINS = ("binary_sensor", "_fault_mains_failure")
POWER_SUPPLY = ("binary_sensor", "_fault_power_supply_fault")
PANEL_OPEN = ("binary_sensor", "_panel_open")
PANEL_DISLODGED = ("binary_sensor", "_panel_dislodged")
INSTALLER = ("binary_sensor", "_installer_enabled")
VOLTAGE = ("sensor", "_supply_voltage")

# Bytes 0-1 of the faults register: the mains (byte 0 bit 3) and the power
# supply (byte 1 bit 5)
MAINS_AND_POWER_SUPPLY = bytes((0b1000, 0b100000))


def faults_bytes(flags: bytes, raw_voltage: int = 910) -> bytes:
    """Bytes 0-3 of the faults register: fault flags, then the voltage."""
    return flags + raw_voltage.to_bytes(2, "little")


def state(hass: HomeAssistant, entry: ConfigEntry, entity: tuple[str, str]):
    """An entity's state object."""
    return hass.states.get(entity_id_for(hass, entry, entity))


async def test_entities_and_ids(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """IDs, device classes and categories; every one enabled."""
    registry = er.async_get(hass)
    expected = {
        FAULT: ("binary_sensor.test_panel_fault", "problem", None),
        MAINS: ("binary_sensor.test_panel_mains_failure", "problem", "diagnostic"),
        ("binary_sensor", "_fault_tamper_or_device_loss"): (
            "binary_sensor.test_panel_tamper_or_device_loss",
            "problem",
            "diagnostic",
        ),
        PANEL_OPEN: ("binary_sensor.test_panel_panel_open", "tamper", None),
        PANEL_DISLODGED: ("binary_sensor.test_panel_panel_dislodged", "tamper", None),
        INSTALLER: ("binary_sensor.test_panel_installer_enabled", None, "diagnostic"),
        VOLTAGE: ("sensor.test_panel_supply_voltage", "voltage", "diagnostic"),
    }
    for entity, (entity_id, device_class, category) in expected.items():
        assert entity_id_for(hass, entry, entity) == entity_id
        found = registry.async_get(entity_id)
        assert found.disabled_by is None
        assert found.entity_category == (
            None if category is None else EntityCategory(category)
        )
        assert hass.states.get(entity_id).attributes.get("device_class") == (
            device_class
        )


async def test_one_sensor_per_fault(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Every fault but the keypad fault has its own sensor."""
    assert set(FAULT_SENSORS) == set(Fault) - {Fault.KEYPAD_FAULT}
    registry = er.async_get(hass)
    for fault in Fault:
        entity_id = registry.async_get_entity_id(
            "binary_sensor", DOMAIN, f"{entry.entry_id}_fault_{fault.value}"
        )
        assert (entity_id is None) is (fault is Fault.KEYPAD_FAULT), fault
        if entity_id is not None:
            assert hass.states.get(entity_id).state == "off"


async def test_faults_follow_the_panel(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel
) -> None:
    """The summary and the sensor of each fault come on and go off."""
    assert state(hass, entry, FAULT).state == "off"
    assert state(hass, entry, FAULT).attributes["faults"] == []

    panel.state.faults = faults_bytes(MAINS_AND_POWER_SUPPLY)
    await refresh(hass, entry)
    summary = state(hass, entry, FAULT)
    assert summary.state == "on"
    assert summary.attributes["faults"] == ["mains_failure", "power_supply_fault"]
    assert state(hass, entry, MAINS).state == "on"
    assert state(hass, entry, POWER_SUPPLY).state == "on"
    assert state(hass, entry, ("binary_sensor", "_fault_battery_failure")).state == (
        "off"
    )

    panel.state.faults = faults_bytes(bytes(2))
    await refresh(hass, entry)
    assert state(hass, entry, FAULT).state == "off"
    assert state(hass, entry, MAINS).state == "off"


async def test_keypad_fault_is_not_counted(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel
) -> None:
    """The keypad fault (byte 1 bit 7) has no sensor and is not in the
    summary."""
    panel.state.faults = faults_bytes(bytes((0, 0x80)))
    await refresh(hass, entry)
    assert state(hass, entry, FAULT).state == "off"
    assert state(hass, entry, FAULT).attributes["faults"] == []


async def test_panel_tamper_and_installer(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel
) -> None:
    """The panel's cover and wall tamper, and the installer flag."""
    assert state(hass, entry, PANEL_OPEN).state == "off"
    assert state(hass, entry, PANEL_DISLODGED).state == "off"
    assert state(hass, entry, INSTALLER).state == "on"

    panel.state.panel_open = True
    panel.state.installer_enabled = False
    await refresh(hass, entry)
    assert state(hass, entry, PANEL_OPEN).state == "on"
    assert state(hass, entry, PANEL_DISLODGED).state == "off"
    assert state(hass, entry, INSTALLER).state == "off"
    # The panel's own tamper is not a fault of the summary
    assert state(hass, entry, FAULT).state == "off"

    panel.state.panel_open = False
    panel.state.panel_dislodged = True
    await refresh(hass, entry)
    assert state(hass, entry, PANEL_OPEN).state == "off"
    assert state(hass, entry, PANEL_DISLODGED).state == "on"


async def test_supply_voltage(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel
) -> None:
    """Volts, with long-term statistics, shown with one decimal."""
    voltage = state(hass, entry, VOLTAGE)
    assert voltage.state == "13.8"
    assert voltage.attributes["unit_of_measurement"] == "V"
    assert voltage.attributes["state_class"] == "measurement"
    registry_entry = er.async_get(hass).async_get(voltage.entity_id)
    assert registry_entry.options["sensor"]["suggested_display_precision"] == 1

    panel.state.faults = faults_bytes(bytes(2), raw_voltage=800)
    await refresh(hass, entry)
    assert state(hass, entry, VOLTAGE).state == "12.13"


async def test_unavailable_when_the_panel_cannot_be_read(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel
) -> None:
    """Like every entity read from the panel."""
    await panel.stop()
    await refresh(hass, entry)
    for entity in (FAULT, MAINS, PANEL_OPEN, INSTALLER, VOLTAGE):
        assert state(hass, entry, entity).state == STATE_UNAVAILABLE, entity


async def test_not_created_without_a_profile(
    hass: HomeAssistant, panel: FakePanel
) -> None:
    """A panel handled with another model's layout: its faults register is
    not read, so these entities are not created (programming mode is, as
    before, and unavailable)."""
    stored = await stored_configuration(panel)
    panel.state.firmware = "6.07 00999  "
    entry = entry_for(panel, stored)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    registry = er.async_get(hass)
    for suffix in (
        "_fault",
        "_fault_mains_failure",
        "_panel_open",
        "_installer_enabled",
    ):
        assert (
            registry.async_get_entity_id(
                "binary_sensor", DOMAIN, f"{entry.entry_id}{suffix}"
            )
            is None
        ), suffix
    assert (
        registry.async_get_entity_id(
            "sensor", DOMAIN, f"{entry.entry_id}_supply_voltage"
        )
        is None
    )
    programming = registry.async_get_entity_id(
        "binary_sensor", DOMAIN, f"{entry.entry_id}_programming_mode"
    )
    assert hass.states.get(programming).state == STATE_UNAVAILABLE
    await unload_all(hass)


@pytest.mark.scheduled_polling
async def test_follow_the_panel_state_group(
    hass: HomeAssistant,
    panel: FakePanel,
    clock: FakeTime,  # noqa: F811
) -> None:
    """Between full reads, the panel state group alone brings a new fault,
    the panel's tamper and the voltage, at its interval (60 s)."""
    entry = await add_entry(hass, panel)
    panel.state.faults = faults_bytes(MAINS_AND_POWER_SUPPLY, raw_voltage=800)
    panel.state.panel_open = True
    with patch.object(
        SmartLivingPanel, "read_status", side_effect=AssertionError("full read")
    ):
        await advance(hass, clock, 59)
        assert state(hass, entry, MAINS).state == "off"
        assert state(hass, entry, VOLTAGE).state == "13.8"
        await advance(hass, clock, 1)
    assert state(hass, entry, FAULT).state == "on"
    assert state(hass, entry, FAULT).attributes["faults"] == [
        "mains_failure",
        "power_supply_fault",
    ]
    assert state(hass, entry, MAINS).state == "on"
    assert state(hass, entry, PANEL_OPEN).state == "on"
    assert state(hass, entry, VOLTAGE).state == "12.13"
    await unload_all(hass)
