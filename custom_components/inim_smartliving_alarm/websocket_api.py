"""The integration's websocket command for dashboards.

`inim_smartliving_alarm/dashboard` gives, for each loaded panel (or the one
asked for by its entry or device), the entity IDs of its entities grouped as
a dashboard shows them, with the items' numbers and panel labels. It is
built from the entity registry, so renamed entity IDs are followed and
disabled entities are left out, and from the stored configuration and the
selection in the options. It holds no PIN and no other secret: any logged-in
user may call it, as dashboards are for every user.
"""

from collections.abc import Mapping
from typing import Any

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
import voluptuous as vol

from .const import CONF_AREAS, CONF_PANEL_NAME, CONF_ZONES, DOMAIN
from .protocol.status import Fault
from .selection import (
    imported_outputs,
    is_dimmer,
    panel_config,
    scenario_actions,
    scenarios_with_button,
    selected,
)
from .stored_config import (
    area_label,
    keypad_names,
    scenario_label,
    stored_zones,
    zone_label,
)
from .thermostats import selected_keypads

WS_TYPE_DASHBOARD = f"{DOMAIN}/dashboard"

# The panel commands with a button, in the order the dashboard shows them
_PANEL_COMMANDS = ("stop_sirens", "clear_call_queue")


@callback
def async_register_websocket_commands(hass: HomeAssistant) -> None:
    """Register the integration's websocket commands."""
    websocket_api.async_register_command(hass, ws_dashboard)


@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_TYPE_DASHBOARD,
        vol.Exclusive("entry_id", "panel"): str,
        vol.Exclusive("device_id", "panel"): str,
    }
)
@callback
def ws_dashboard(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Each loaded panel's entities, grouped for a dashboard."""
    entries = hass.config_entries.async_entries(DOMAIN)
    if "device_id" in msg:
        device = dr.async_get(hass).async_get(msg["device_id"])
        ids = device.config_entries if device is not None else set()
        entries = [entry for entry in entries if entry.entry_id in ids]
        if not entries:
            connection.send_error(
                msg["id"], websocket_api.ERR_NOT_FOUND, "Panel device not found"
            )
            return
    elif "entry_id" in msg:
        entries = [entry for entry in entries if entry.entry_id == msg["entry_id"]]
        if not entries:
            connection.send_error(
                msg["id"], websocket_api.ERR_NOT_FOUND, "Panel not found"
            )
            return
    connection.send_result(
        msg["id"],
        {
            "panels": [
                panel_entities(hass, entry)
                for entry in entries
                if entry.state is ConfigEntryState.LOADED
            ]
        },
    )


def panel_entities(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, Any]:
    """One panel's entities, grouped for a dashboard.

    Items are listed in the panel's order; an item none of whose entities
    is in the registry and enabled is left out. A label is the panel's
    name of the item, empty when it has none or only the default one.
    """
    config = panel_config(entry.data)
    options = entry.options
    entity_ids = _enabled_entities(hass, entry)

    def entity(suffix: str) -> str | None:
        return entity_ids.get(suffix)

    areas = []
    for number in selected(options, config, CONF_AREAS):
        area = {
            "select": entity(f"area_mode_select_{number}"),
            "switch": entity(f"area_switch_{number}"),
            "alarm": entity(f"area_{number}_alarm_bs"),
            "tamper": entity(f"area_{number}_tamper_bs"),
            "alarm_memory": entity(f"area_{number}_triggered_bs"),
        }
        if any(area.values()):
            label = _label(area_label(config, number), "Area", number)
            areas.append({"number": number, "label": label, **area})
    return {
        "entry_id": entry.entry_id,
        "device_id": panel_device_id(hass, entry),
        "title": entry.data.get(CONF_PANEL_NAME) or entry.title,
        "alarm_panel": entity("alarm_control_panel"),
        "active_scenario": entity("active_scenario_name"),
        "supply_voltage": entity("supply_voltage"),
        "fault": entity("fault"),
        "faults": [
            entity_id
            for fault in Fault
            if (entity_id := entity(f"fault_{fault.value}")) is not None
        ],
        "event_log": entity("event_log"),
        "commands": {
            key: entity_id
            for key in _PANEL_COMMANDS
            if (entity_id := entity(key)) is not None
        },
        "scenarios": [
            {
                "number": number,
                "label": _label(scenario_label(config, number), "Scenario", number),
                "button": button,
                # Lit while the scenario is the active one
                "active": entity(f"scenario_{number - 1}_active_bs"),
                "actions": scenario_actions(config, number),
            }
            for number in scenarios_with_button(options, config)
            if (button := entity(f"scenario_button_{number - 1}")) is not None
        ],
        "areas": areas,
        "zone_groups": _zone_groups(
            config, options, entity_ids, [area["number"] for area in areas]
        ),
        "outputs": [
            {
                "number": item.number,
                "fixed": item.fixed,
                "label": item.name,
                "entity": output,
                "dimmer": is_dimmer(item),
            }
            for item in imported_outputs(options, config)
            if (output := entity(item.unique_suffix)) is not None
        ],
        "thermostats": _thermostats(config, options, entity_ids),
    }


def panel_device_id(hass: HomeAssistant, entry: ConfigEntry) -> str | None:
    """The ID of the panel's device; None before it is registered."""
    return next(
        (
            device.id
            for device in dr.async_entries_for_config_entry(
                dr.async_get(hass), entry.entry_id
            )
            if (DOMAIN, entry.entry_id) in device.identifiers
        ),
        None,
    )


def _enabled_entities(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, str]:
    """The entry's enabled entities: unique ID after the entry ID -> entity ID."""
    prefix = f"{entry.entry_id}_"
    return {
        registered.unique_id.removeprefix(prefix): registered.entity_id
        for registered in er.async_entries_for_config_entry(
            er.async_get(hass), entry.entry_id
        )
        if registered.disabled_by is None and registered.unique_id.startswith(prefix)
    }


def _label(label: str, kind: str, number: int) -> str:
    """The panel's label of an item; empty for the default one ("Zone 3")."""
    return "" if label == f"{kind} {number}" else label


def _zone_groups(
    config: Mapping[str, Any],
    options: Mapping[str, Any],
    entity_ids: Mapping[str, str],
    areas: list[int],
) -> list[dict[str, Any]]:
    """The listed zones grouped by area.

    A zone goes with the first of its areas that the dashboard lists; zones
    in none of them come last, in a group without an area (None).
    """
    chosen = set(selected(options, config, CONF_ZONES))
    groups: dict[int | None, list[dict[str, Any]]] = {}
    for zone in stored_zones(config):
        number = zone.number
        if number not in chosen or not zone.exists:
            continue
        sensor = entity_ids.get(f"zone_{number}")
        included = entity_ids.get(f"zone_enabled_switch_{number}")
        if sensor is None and included is None:
            continue
        group = next((area for area in zone.areas if area in areas), None)
        groups.setdefault(group, []).append(
            {
                "number": number,
                "label": _label(zone_label(config, number), "Zone", number),
                "sensor": sensor,
                "included": included,
            }
        )
    order = [area for area in areas if area in groups]
    if None in groups:
        order.append(None)
    return [
        {
            "area": area,
            "label": ""
            if area is None
            else _label(area_label(config, area), "Area", area),
            "zones": groups[area],
        }
        for area in order
    ]


def _thermostats(
    config: Mapping[str, Any],
    options: Mapping[str, Any],
    entity_ids: Mapping[str, str],
) -> list[dict[str, Any]]:
    """The selected keypads' thermostats."""
    names = keypad_names(config)
    thermostats = []
    for keypad in selected_keypads(options, config):
        number = keypad + 1
        climate = entity_ids.get(f"thermostat_{number}")
        if climate is None:
            continue
        name = names[keypad] if keypad < len(names) else ""
        thermostats.append(
            {
                "keypad": number,
                "label": _label(name, "Keypad", number),
                "entity": climate,
            }
        )
    return thermostats
