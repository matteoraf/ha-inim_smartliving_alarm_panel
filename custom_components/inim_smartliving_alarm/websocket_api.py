"""The integration's websocket commands: dashboards and the configuration page.

`inim_smartliving_alarm/dashboard` gives, for each loaded panel (or the one
asked for by its entry or device), the entity IDs of its entities grouped as
a dashboard shows them, with the items' numbers and panel labels, what the
alarm cards tell of each zone (its areas, whether it is delayed, can be
bypassed, is in the user code's areas) and the group of each event code. It
is built from the entity registry, so renamed entity IDs are followed and
disabled entities are left out, and from the stored configuration and the
selection in the options. It holds no PIN and no other secret: any logged-in
user may call it, as dashboards are for every user.

`inim_smartliving_alarm/readiness/subscribe` pushes, for one loaded panel,
the zones predicted not ready per scenario and per area (see
card_readiness: no panel reads) and the zones bypassed to arm that are to
be included again on disarm, each time they change.
`inim_smartliving_alarm/readiness/predict` gives the prediction for a mode
per area chosen on a dashboard (no panel reads), and
`inim_smartliving_alarm/readiness/check` the panel's own answer for a mode
per area or a scenario, before a command is confirmed. Any logged-in user
may call them: the replies hold zone numbers only.

`inim_smartliving_alarm/command` arms or disarms areas, activates a
scenario, stops the sirens or bypasses a zone, as the actions and the
buttons and switches do, with the connection's user: the alarm cards send a
restricted user's commands this way, with the code, so that the code is
never in an action call. The dashboard reply says, per panel, whether the
viewing user is restricted (its code field) and leaves the outputs out for
a restricted user.

`inim_smartliving_alarm/configuration` gives, for each loaded panel (or the
one asked for by its entry), the programming stored at the last
configuration read (see configuration_page.py) and what the integration
knows about it: the last configuration check and the next one, the panel
clock's offset, the polling intervals and the open repairs. Only admins
may call it. Nothing is read from the panel.

`inim_smartliving_alarm/private_data` reads, for one loaded panel and only
when asked, the user codes with their PINs, the installer code, the phone
numbers, the key serials, the panel's serial number and what the board
says about itself (see private_data.py), for the configuration page's
private data tab. Only admins may call it. The reply is sent and dropped:
nothing of it is stored or logged, and an error says what went wrong
without any of it. While Home Assistant logs its websocket messages (debug
level), which would put the reply in the log, the command is refused and
nothing is read.
"""

from collections.abc import Mapping
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er
import voluptuous as vol

from .api import PANEL_ERRORS, ProgrammingModeError, SmartLivingPanel
from .attribute_values import ARM_MODE_TEXT
from .card_readiness import PanelChecks, predict, shared_not_ready, snapshot
from .configuration_page import RegisteredEntity, configuration_page
from .const import (
    ATTR_BYPASS_NOT_READY,
    ATTR_CODE,
    ATTR_FORCE_ARM,
    BOARD_SMARTLAN_SI,
    CONF_AREAS,
    CONF_BOARD,
    CONF_HOST,
    CONF_PANEL_NAME,
    CONF_SCENARIOS,
    CONF_ZONES,
    DATA_BYPASS_MEMORY,
    DATA_COORDINATOR,
    DATA_PANEL,
    DOMAIN,
)
from .discovery import async_board_reply
from .ha_code import guards_for_scenario, is_restricted, viewer_code
from .issues import active_issues
from .polling import SLOW_POLLING_INTERVAL, option_value
from .private_data import (
    ERROR_DEBUG_LOG,
    ERROR_PROGRAMMING,
    ERROR_UNAVAILABLE,
    PRIVATE_BLOCKS,
    private_data,
)
from .protocol.event_types import EVENT_GROUPS
from .protocol.status import Fault
from .selection import (
    imported_outputs,
    is_dimmer,
    panel_config,
    scenario_actions,
    scenarios_with_button,
    selected,
)
from .services import (
    ARM_AREA_MODES,
    async_activate_imported_scenario,
    async_arm_areas,
    async_bypass_zone,
    async_stop_sirens,
)
from .stored_config import (
    area_label,
    keypad_names,
    scenario_label,
    stored_user_code,
    stored_zones,
    zone_label,
    zone_records,
)
from .thermostats import selected_keypads

if TYPE_CHECKING:
    from .coordinator import InimDataUpdateCoordinator
    from .protocol.config import UserCode

WS_TYPE_DASHBOARD = f"{DOMAIN}/dashboard"
WS_TYPE_CONFIGURATION = f"{DOMAIN}/configuration"
WS_TYPE_PRIVATE_DATA = f"{DOMAIN}/private_data"
WS_TYPE_READINESS_SUBSCRIBE = f"{DOMAIN}/readiness/subscribe"
WS_TYPE_READINESS_PREDICT = f"{DOMAIN}/readiness/predict"
WS_TYPE_READINESS_CHECK = f"{DOMAIN}/readiness/check"
WS_TYPE_COMMAND = f"{DOMAIN}/command"
# Where a command came from, as the wrong code log line and event name it
SOURCE_CARDS = "alarm_cards"
# Where the entries' panel checks are kept (hass.data)
_PANEL_CHECKS = f"{DOMAIN}_readiness_checks"

# The modes a dashboard may ask about, by their action words
_TARGET_MODES = {text: mode for mode, text in ARM_MODE_TEXT.items()}
_AREA_MODES = vol.All(
    {vol.All(vol.Coerce(int), vol.Range(min=1)): vol.In(list(_TARGET_MODES))},
    vol.Length(min=1),
)

# The panel commands with a button, in the order the dashboard shows them
_PANEL_COMMANDS = ("stop_sirens", "clear_call_queue")


@callback
def async_register_websocket_commands(hass: HomeAssistant) -> None:
    """Register the integration's websocket commands."""
    websocket_api.async_register_command(hass, ws_dashboard)
    websocket_api.async_register_command(hass, ws_configuration)
    websocket_api.async_register_command(hass, ws_private_data)
    websocket_api.async_register_command(hass, ws_readiness_subscribe)
    websocket_api.async_register_command(hass, ws_readiness_predict)
    websocket_api.async_register_command(hass, ws_readiness_check)
    websocket_api.async_register_command(hass, ws_command)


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
                panel_entities(hass, entry, connection.user.id)
                for entry in entries
                if entry.state is ConfigEntryState.LOADED
            ]
        },
    )


def panel_entities(
    hass: HomeAssistant, entry: ConfigEntry, user_id: str | None = None
) -> dict[str, Any]:
    """One panel's entities, grouped for a dashboard, for a user.

    Items are listed in the panel's order; an item none of whose entities
    is in the registry and enabled is left out. A label is the panel's
    name of the item, empty when it has none or only the default one.
    code is None unless the user is restricted (see ha_code.viewer_code);
    a restricted user gets no outputs.
    """
    config = panel_config(entry.data)
    options = entry.options
    entity_ids = _enabled_entities(hass, entry)
    code = _user_code(hass, entry, config)

    def entity(suffix: str) -> str | None:
        return entity_ids.get(suffix)

    areas: list[dict[str, Any]] = []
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
            areas.append(
                {
                    "number": number,
                    "label": label,
                    **area,
                    "operable": code is None or code.may_operate(number),
                }
            )
    return {
        "entry_id": entry.entry_id,
        "device_id": panel_device_id(hass, entry),
        "title": entry.data.get(CONF_PANEL_NAME) or entry.title,
        "code": viewer_code(entry, user_id),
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
                # What it does that may need a restricted user's code:
                # disarm, arm, output (see ha_code)
                "guards": sorted(guards_for_scenario(config, number)),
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
            and not is_restricted(entry, user_id)
        ],
        "thermostats": _thermostats(config, options, entity_ids),
        "zones": _zone_facts(config, code),
        "event_groups": {str(code): str(group) for code, group in EVENT_GROUPS.items()},
    }


def _user_code(
    hass: HomeAssistant, entry: ConfigEntry, config: Mapping[str, Any]
) -> "UserCode | None":
    """The PIN's user code: the panel's live record, else the stored one;
    None when neither is known."""
    panel = hass.data.get(DOMAIN, {}).get(entry.entry_id, {}).get(DATA_PANEL)
    live = getattr(panel, "user_code", None)
    return live if live is not None else stored_user_code(config)


def _zone_facts(
    config: Mapping[str, Any], code: "UserCode | None"
) -> dict[str, dict[str, Any]]:
    """Every zone on the panel, by number: its label and areas, and what the
    alarm cards tell of it.

    delayed: a delayed, delayed viewable or route zone, which Arm with bypass
    leaves as it is; unbypassable: one the panel may not bypass, or whose
    physical slot is not known; operable: one of its areas is the user
    code's (also when either is not known).
    """
    records = zone_records(config) or []
    facts: dict[str, dict[str, Any]] = {}
    for zone in stored_zones(config):
        if not zone.exists:
            continue
        index = zone.number - 1
        record = records[index] if index < len(records) else None
        facts[str(zone.number)] = {
            "label": _label(zone_label(config, zone.number), "Zone", zone.number),
            "areas": list(zone.areas),
            "delayed": record is not None and record.delayed,
            "unbypassable": zone.slot is None
            or (record is not None and record.unbypassable),
            "operable": code is None or not zone.areas or code.shares_area(zone.areas),
        }
    return facts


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
                "tamper": entity_ids.get(f"zone_tamper_{number}"),
                "alarm_memory": entity_ids.get(f"zone_triggered_{number}"),
            }
        )
    order: list[int | None] = [area for area in areas if area in groups]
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


# ------------------------------------------------------ the configuration page


@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_TYPE_CONFIGURATION,
        vol.Optional("entry_id"): str,
    }
)
@websocket_api.require_admin
@callback
def ws_configuration(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Each loaded panel's stored programming, for the configuration page."""
    entries = hass.config_entries.async_entries(DOMAIN)
    if "entry_id" in msg:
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
                panel_configuration(hass, entry)
                for entry in entries
                if entry.state is ConfigEntryState.LOADED
            ]
        },
    )


def panel_configuration(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, Any]:
    """One panel's stored programming and the integration's view of it."""
    entry_data = hass.data.get(DOMAIN, {}).get(entry.entry_id) or {}
    panel = entry_data.get(DATA_PANEL)
    index = None if panel is None else panel.user_code_index
    page = configuration_page(
        panel_config(entry.data),
        entry.options,
        _registered_entities(hass, entry),
        None if index is None else index + 1,
    )
    page["panel"]["board"] = entry.data.get(CONF_BOARD, BOARD_SMARTLAN_SI)
    return {
        "entry_id": entry.entry_id,
        "device_id": panel_device_id(hass, entry),
        "title": entry.data.get(CONF_PANEL_NAME) or entry.title,
        **page,
        "integration": _integration(hass, entry, entry_data.get(DATA_COORDINATOR)),
    }


def _registered_entities(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, RegisteredEntity]:
    """The entry's entities, enabled or not, by unique ID after the entry ID."""
    prefix = f"{entry.entry_id}_"
    return {
        registered.unique_id.removeprefix(prefix): RegisteredEntity(
            entity_id=registered.entity_id,
            enabled=registered.disabled_by is None,
            device_class=registered.device_class or registered.original_device_class,
        )
        for registered in er.async_entries_for_config_entry(
            er.async_get(hass), entry.entry_id
        )
        if registered.unique_id.startswith(prefix)
    }


def _integration(
    hass: HomeAssistant,
    entry: ConfigEntry,
    coordinator: "InimDataUpdateCoordinator | None",
) -> dict[str, Any]:
    """The configuration check, the panel clock, polling and repairs."""
    repairs = [
        {"issue": issue["issue"], "created": issue["created"]}
        for issue in active_issues(hass, entry.entry_id)
    ]
    found: dict[str, Any] = {
        "configuration_check": None,
        "next_check": None,
        "panel_clock": None,
        "polling": None,
        "repairs": repairs,
    }
    if coordinator is None:
        return found
    next_check = coordinator.config_check.next_check
    slow = coordinator.slow_polling
    until = coordinator.slow_polling_until
    found |= {
        "configuration_check": coordinator.config_check.last,
        "next_check": None if next_check is None else next_check.isoformat(),
        "panel_clock": coordinator.clock.as_dict(),
        "polling": {
            "intervals": {
                str(group): seconds for group, seconds in coordinator.intervals.items()
            },
            "slow_polling": slow,
            "slow_interval": option_value(entry.options, SLOW_POLLING_INTERVAL)
            if slow
            else None,
            "slow_polling_until": None if until is None else until.isoformat(),
            "turned_off": entry.pref_disable_polling,
        },
    }
    return found


# --------------------------------------------------------------- private data


@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_TYPE_PRIVATE_DATA,
        vol.Required("entry_id"): str,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_private_data(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """One panel's private data, read from the panel now."""
    entry = _loaded(hass, connection, msg)
    if entry is None:
        return
    if connection.logger.isEnabledFor(logging.DEBUG):
        # Home Assistant would log the reply with every message it sends
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key=ERROR_DEBUG_LOG
        )
    panel: SmartLivingPanel = hass.data[DOMAIN][entry.entry_id][DATA_PANEL]
    try:
        reads = await panel.read_report_blocks(PRIVATE_BLOCKS)
    except ProgrammingModeError:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key=ERROR_PROGRAMMING
        ) from None
    except (*PANEL_ERRORS, TimeoutError, OSError):
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key=ERROR_UNAVAILABLE
        ) from None
    board = entry.data.get(CONF_BOARD, BOARD_SMARTLAN_SI)
    reply = await _board_reply(panel, entry.data[CONF_HOST], board)
    connection.send_result(
        msg["id"],
        {
            "entry_id": entry.entry_id,
            **private_data(reads, panel_config(entry.data), board, reply),
        },
    )


async def _board_reply(panel: SmartLivingPanel, host: str, board: str) -> bytes | None:
    """The board's own reply: over TCP from a SmartLAN/SI board, which
    answers from anywhere; else (or when it is in use) the broadcast search,
    which only reaches the board's own network."""
    reply = None
    if board == BOARD_SMARTLAN_SI:
        reply = await panel.board_reply()
    if reply is None:
        reply = await async_board_reply(host, board)
    return reply


# ------------------------------------------------------------------ readiness


def _loaded(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> ConfigEntry | None:
    """The loaded entry asked for; None (after an error reply) otherwise."""
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    if (
        entry is None
        or entry.domain != DOMAIN
        or entry.state is not ConfigEntryState.LOADED
        or entry.entry_id not in hass.data.get(DOMAIN, {})
    ):
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Panel not found")
        return None
    return entry


def _readiness(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, Any] | None:
    """The predictions and the zones to include again on disarm; None
    before the first poll."""
    data = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    if data is None or data[DATA_COORDINATOR].data is None:
        return None
    status = data[DATA_COORDINATOR].data.status
    memory = data[DATA_BYPASS_MEMORY]
    return {
        **snapshot(entry.options, panel_config(entry.data), status),
        "reinclude": [
            {"zone": record.zone, "refused": record.refused} for record in memory.zones
        ],
    }


@websocket_api.websocket_command(
    {vol.Required("type"): WS_TYPE_READINESS_SUBSCRIBE, vol.Required("entry_id"): str}
)
@callback
def ws_readiness_subscribe(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Push the predictions and the zones to include again, when they change."""
    entry = _loaded(hass, connection, msg)
    if entry is None:
        return
    data = hass.data[DOMAIN][entry.entry_id]
    last: dict[str, Any] | None = None

    @callback
    def push() -> None:
        nonlocal last
        value = _readiness(hass, entry)
        if value is None or value == last:
            return
        last = value
        connection.send_message(websocket_api.event_message(msg["id"], value))

    unsubscribe = (
        data[DATA_COORDINATOR].async_add_listener(push),
        data[DATA_BYPASS_MEMORY].async_add_listener(push),
    )

    @callback
    def stop() -> None:
        for undo in unsubscribe:
            undo()

    connection.subscriptions[msg["id"]] = stop
    connection.send_result(msg["id"])
    push()


@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_TYPE_READINESS_PREDICT,
        vol.Required("entry_id"): str,
        vol.Required("area_modes"): _AREA_MODES,
    }
)
@callback
def ws_readiness_predict(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """The zones predicted not ready for a mode per area (no panel reads)."""
    entry = _loaded(hass, connection, msg)
    if entry is None:
        return
    coordinator = hass.data[DOMAIN][entry.entry_id][DATA_COORDINATOR]
    if coordinator.data is None:
        connection.send_result(msg["id"], {"zones": []})
        return
    target = {area: _TARGET_MODES[text] for area, text in msg["area_modes"].items()}
    zones = predict(panel_config(entry.data), coordinator.data.status, target)
    connection.send_result(msg["id"], {"zones": zones})


def _panel_checks(hass: HomeAssistant, entry: ConfigEntry) -> PanelChecks:
    """The entry's panel checks; dropped when the entry is unloaded."""
    kept: dict[str, PanelChecks] = hass.data.setdefault(_PANEL_CHECKS, {})
    checks = kept.get(entry.entry_id)
    if checks is None:
        checks = kept[entry.entry_id] = PanelChecks()

        @callback
        def drop() -> None:
            kept.pop(entry.entry_id, None)

        entry.async_on_unload(drop)
    return checks


@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_TYPE_READINESS_CHECK,
        vol.Required("entry_id"): str,
        vol.Exclusive("area_modes", "target"): _AREA_MODES,
        vol.Exclusive("scenario", "target"): vol.All(vol.Coerce(int), vol.Range(min=1)),
    }
)
@websocket_api.async_response
async def ws_readiness_check(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """The panel's own list of zones not ready for a target."""
    entry = _loaded(hass, connection, msg)
    if entry is None:
        return
    config = panel_config(entry.data)
    panel: SmartLivingPanel = hass.data[DOMAIN][entry.entry_id][DATA_PANEL]
    checks = _panel_checks(hass, entry)
    if "scenario" in msg:
        number = msg["scenario"]
        if number not in selected(entry.options, config, CONF_SCENARIOS):
            connection.send_error(
                msg["id"], websocket_api.ERR_NOT_FOUND, "Scenario not imported"
            )
            return
        key: Any = ("scenario", number)

        async def read() -> frozenset[int]:
            return await panel.not_ready_zones(number - 1)

    elif "area_modes" in msg:
        modes = {area: _TARGET_MODES[text] for area, text in msg["area_modes"].items()}
        imported = selected(entry.options, config, CONF_AREAS)
        if any(area not in imported for area in modes):
            connection.send_error(
                msg["id"], websocket_api.ERR_NOT_FOUND, "Area not imported"
            )
            return
        key = ("areas", tuple(sorted(modes.items())))
        coordinator = hass.data[DOMAIN][entry.entry_id][DATA_COORDINATOR]
        shared = shared_not_ready(
            config,
            coordinator.data.status if coordinator.data is not None else None,
            modes,
        )

        async def read() -> frozenset[int]:
            # As the command checks: each area's read, and the zones of
            # areas armed together
            return await panel.not_ready_for_areas(modes) | shared

    else:
        connection.send_error(
            msg["id"], websocket_api.ERR_INVALID_FORMAT, "Give area_modes or scenario"
        )
        return
    try:
        zones = await checks.check(key, read)
    except PANEL_ERRORS as err:
        connection.send_error(
            msg["id"], "unavailable", f"The panel did not answer: {err}"
        )
        return
    connection.send_result(msg["id"], {"zones": sorted(zone + 1 for zone in zones)})


# ------------------------------------------------------------------ commands


@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_TYPE_COMMAND,
        vol.Required("entry_id"): str,
        vol.Optional(ATTR_CODE): str,
        vol.Exclusive("area_modes", "command"): vol.All(
            {vol.All(vol.Coerce(int), vol.Range(min=1)): vol.In(list(ARM_AREA_MODES))},
            vol.Length(min=1),
        ),
        vol.Exclusive("scenario", "command"): vol.All(
            vol.Coerce(int), vol.Range(min=1)
        ),
        vol.Exclusive("stop_sirens", "command"): True,
        vol.Exclusive("bypass_zone", "command"): vol.All(
            vol.Coerce(int), vol.Range(min=1)
        ),
        vol.Optional(ATTR_FORCE_ARM, default=False): bool,
        vol.Optional(ATTR_BYPASS_NOT_READY, default=False): bool,
    }
)
@websocket_api.async_response
async def ws_command(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """One command from the alarm cards, with the connection's user.

    The same checks as the actions, the buttons and the switches; errors
    are sent with their translation keys.
    """
    entry = _loaded(hass, connection, msg)
    if entry is None:
        return
    if msg[ATTR_FORCE_ARM] and msg[ATTR_BYPASS_NOT_READY]:
        connection.send_error(
            msg["id"],
            websocket_api.ERR_INVALID_FORMAT,
            "Give force or bypass_not_ready, not both",
        )
        return
    common: dict[str, Any] = {
        "context": connection.context(msg),
        "code": msg.get(ATTR_CODE),
        "source": SOURCE_CARDS,
    }
    if "area_modes" in msg:
        await async_arm_areas(
            hass,
            entry,
            {area: ARM_AREA_MODES[text] for area, text in msg["area_modes"].items()},
            force=msg[ATTR_FORCE_ARM],
            bypass_not_ready=msg[ATTR_BYPASS_NOT_READY],
            **common,
        )
    elif "scenario" in msg:
        await async_activate_imported_scenario(
            hass,
            entry,
            msg["scenario"],
            force=msg[ATTR_FORCE_ARM],
            bypass_not_ready=msg[ATTR_BYPASS_NOT_READY],
            **common,
        )
    elif "stop_sirens" in msg:
        await async_stop_sirens(hass, entry, **common)
    elif "bypass_zone" in msg:
        await async_bypass_zone(hass, entry, msg["bypass_zone"], **common)
    else:
        connection.send_error(
            msg["id"],
            websocket_api.ERR_INVALID_FORMAT,
            "Give area_modes, scenario, stop_sirens or bypass_zone",
        )
        return
    connection.send_result(msg["id"])
