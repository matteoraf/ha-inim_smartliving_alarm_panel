"""The panel's programming for the configuration page, from the stored configuration.

Plain values with stable keys: numbers, the panel's labels (empty when an
item has none), enum and option keys in lower case, times as a value and
a unit ("s", "min", "ms"), and the entity IDs of the items that have
entities. Areas, zones and scenarios are listed when they are in use on
the panel (a zone with an area, an area with such a zone, a scenario that
changes an area) or imported. Nothing is read from the panel, and no PIN,
phone number or board credential is in it: the user code is given by its
number and name. No Home Assistant imports.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from .attribute_values import value_key
from .const import (
    CONF_AREAS,
    CONF_EVENT_LOG_SIZE,
    CONF_OUTPUTS,
    CONF_SCENARIOS,
    CONF_ZONES,
    DEFAULT_EVENT_LOG_SIZE,
)
from .protocol.commands import ArmMode
from .protocol.config import (
    CodeOption,
    OutputRef,
    OutputRefKind,
    PanelTime,
    SensorKind,
    TerminalBoard,
    TimeUnit,
    slot_location,
)
from .protocol.model import PanelModel
from .selection import (
    OutputItem,
    code_may_activate,
    mapped_scenarios,
    output_items,
    scenario_actions,
    selected,
)
from .stored_config import (
    StoredZone,
    area_count,
    area_names,
    area_records,
    keypad_names,
    name_table,
    output_fault_is_dirty_detector_option,
    own_model,
    peripherals,
    physical_map,
    refuses_not_ready,
    scenario_area_modes,
    scenario_names,
    scenario_outputs,
    stored_model,
    stored_output_mask,
    stored_user_code,
    stored_zones,
    system_info,
    terminal_records,
    zone_names,
    zone_records,
)
from .thermostats import selected_keypads

# The output options listed (the kind covers monostable and dimmer)
OUTPUT_OPTIONS = ("normally_closed", "flashing", "buzzer", "keep_on_restoral", "toggle")
# An area's options, by key
AREA_OPTIONS = (
    "reset_alarm_memory_on_arming",
    "auto_arm_partial",
    "clear_call_queue_on_disarm",
)
# Why a zone has no bypass switch (or why the panel refuses one)
BYPASS_UNBYPASSABLE = "unbypassable"
BYPASS_NOT_IMPORTED = "not_imported"
BYPASS_NO_SLOT = "no_slot"
BYPASS_DISABLED = "disabled"
BYPASS_REASONS = (
    BYPASS_UNBYPASSABLE,
    BYPASS_NOT_IMPORTED,
    BYPASS_NO_SLOT,
    BYPASS_DISABLED,
)
# Why a scenario has no button
NO_BUTTON_NOT_IMPORTED = "not_imported"
NO_BUTTON_USER_CODE = "user_code"
NO_BUTTON_DISABLED = "disabled"
NO_BUTTON_REASONS = (NO_BUTTON_NOT_IMPORTED, NO_BUTTON_USER_CODE, NO_BUTTON_DISABLED)
# Prefix of the options that map an alarm panel mode to a scenario
MAPPING_PREFIX = "scenario_"


@dataclass(frozen=True, slots=True)
class RegisteredEntity:
    """One of the entry's entities in the entity registry."""

    entity_id: str
    enabled: bool
    device_class: str | None = None


def configuration_page(
    config: Mapping[str, Any],
    options: Mapping[str, Any],
    entities: Mapping[str, RegisteredEntity],
    user_code_number: int | None = None,
) -> dict[str, Any]:
    """The stored programming, as the configuration page shows it.

    entities: the entry's entities by unique ID after the entry ID;
    user_code_number: the 1-based number of the PIN's user code, when known.
    """
    return _Page(config, options, entities).build(user_code_number)


def _time(time: PanelTime) -> dict[str, Any]:
    return {
        "value": time.value,
        "unit": "min" if time.unit is TimeUnit.MINUTES else "s",
    }


def _minutes(minutes: int) -> dict[str, Any]:
    return {"value": minutes, "unit": "min"}


def _duration(duration: timedelta) -> dict[str, Any]:
    milliseconds = round(duration.total_seconds() * 1000)
    if milliseconds and milliseconds % 1000 == 0:
        return {"value": milliseconds // 1000, "unit": "s"}
    return {"value": milliseconds, "unit": "ms"}


def _label(names: list[str], number: int) -> str:
    """The panel's label of a 1-based item; empty if it has none."""
    return names[number - 1].strip() if 0 < number <= len(names) else ""


class _Page:
    """Builds the page's sections from one stored configuration."""

    def __init__(
        self,
        config: Mapping[str, Any],
        options: Mapping[str, Any],
        entities: Mapping[str, RegisteredEntity],
    ) -> None:
        self.config = config
        self.options = options
        self.entities = entities
        self.model: PanelModel | None = stored_model(config)
        self.zone_labels = zone_names(config)
        self.keypad_labels = keypad_names(config)
        self.expander_labels = name_table(config, "expanders")
        self.code = stored_user_code(config)
        self.imported = {
            key: set(selected(options, config, key))
            for key in (CONF_AREAS, CONF_ZONES, CONF_SCENARIOS, CONF_OUTPUTS)
        }
        self.zones = self._listed_zones()
        self.areas = self._listed_areas()
        self.outputs = output_items(config)

    # ------------------------------------------------------------ helpers

    def entity(self, suffix: str) -> str | None:
        """An enabled entity's ID; None if it is missing or disabled."""
        found = self.entities.get(suffix)
        return found.entity_id if found is not None and found.enabled else None

    def where(self, slot: int | None) -> dict[str, Any] | None:
        """Where a physical slot's terminal is wired."""
        if slot is None or self.model is None:
            return None
        location = slot_location(slot, self.model)
        if location is None:
            return None
        names = {
            TerminalBoard.EXPANDER: self.expander_labels,
            TerminalBoard.KEYPAD: self.keypad_labels,
        }.get(location.board, [])
        return {
            "board": location.board.value,
            "device": location.device,
            "label": _label(names, location.device or 0),
            "terminal": location.terminal,
        }

    def _listed_zones(self) -> list[StoredZone]:
        imported = self.imported[CONF_ZONES]
        return [
            zone
            for zone in stored_zones(self.config)
            if zone.exists and (zone.areas or zone.number in imported)
        ]

    def _listed_areas(self) -> list[int]:
        used = {area for zone in self.zones if zone.areas for area in zone.areas}
        imported = self.imported[CONF_AREAS]
        return [
            area
            for area in range(1, area_count(self.config) + 1)
            if area in used or area in imported
        ]

    def _programmed_scenarios(self) -> set[int]:
        return {
            number
            for number, modes in scenario_area_modes(self.config).items()
            if any(mode != ArmMode.KEEP for mode in modes.values())
        }

    # ------------------------------------------------------------ sections

    def build(self, user_code_number: int | None) -> dict[str, Any]:
        return {
            "panel": self.panel(),
            "user_code": self.user_code(user_code_number),
            "general_options": self.general_options(),
            "areas": self.area_rows(),
            "zones": self.zone_rows(),
            "scenarios": self.scenario_rows(),
            "outputs": self.output_rows(),
            "devices": self.devices(),
        }

    def panel(self) -> dict[str, Any]:
        info = system_info(self.config)
        model = self.model
        zones_in_use = [zone for zone in self.zones if zone.areas]
        return {
            "model": None if info is None else info.type.lstrip("0") or info.type,
            "firmware": None if info is None else info.version,
            "supported": own_model(self.config) is not None,
            "programmed": {
                "areas": len({a for zone in zones_in_use for a in zone.areas}),
                "zones": len(zones_in_use),
                "scenarios": len(self._programmed_scenarios()),
                "outputs": sum(item.fixed is None for item in self.outputs),
                "fixed_outputs": sum(item.fixed is not None for item in self.outputs),
            },
            "imported": {
                "areas": len(self.imported[CONF_AREAS]),
                "zones": len(self.imported[CONF_ZONES]),
                "scenarios": len(self.imported[CONF_SCENARIOS]),
                "outputs": len(self.imported[CONF_OUTPUTS]),
                "thermostats": len(selected_keypads(self.options, self.config)),
            },
            "event_log": {
                "panel": None if model is None else model.event_ring_size,
                "kept": int(
                    self.options.get(CONF_EVENT_LOG_SIZE, DEFAULT_EVENT_LOG_SIZE)
                ),
            },
        }

    def user_code(self, number: int | None) -> dict[str, Any] | None:
        code = self.code
        if code is None or self.model is None:
            return None
        names = name_table(self.config, "codes")
        code_type = code.type
        return {
            "number": number,
            "label": _label(names, number) if number else "",
            "type": None if code_type is None else code_type.name.lower(),
            "areas": sorted(code.areas),
            "outputs": sorted(
                [terminal + 1 for terminal in code.outputs]
                + [self.model.terminals + fixed for fixed in code.fixed_outputs]
            ),
            "timer": self.timer(code.enabling_timer),
            "options": [
                str(flag.name).lower()
                for flag in CodeOption
                if flag in code.options and flag.name
            ],
        }

    def timer(self, number: int | None) -> dict[str, Any] | None:
        if number is None:
            return None
        return {
            "number": number,
            "label": _label(name_table(self.config, "timers"), number),
        }

    def general_options(self) -> dict[str, Any]:
        refuses = refuses_not_ready(self.config)
        return {
            "refuses_arming_with_zones_not_ready": refuses,
            # Known exactly when the general options are
            "output_fault_is_dirty_detector": None
            if refuses is None
            else output_fault_is_dirty_detector_option(self.config),
        }

    def area_rows(self) -> list[dict[str, Any]]:
        labels = area_names(self.config)
        records = area_records(self.config)
        rows = []
        for number in self.areas:
            row: dict[str, Any] = {
                "number": number,
                "label": _label(labels, number),
                "zones": sum(number in zone.areas for zone in self.zones),
                "imported": number in self.imported[CONF_AREAS],
                "entity": self.entity(f"area_mode_select_{number}")
                or self.entity(f"area_switch_{number}"),
            }
            if records is not None and number <= len(records):
                area = records[number - 1]
                row |= {
                    "exit_time": _time(area.exit_time),
                    "entry_time": _time(area.entry_time),
                    "entry_time_2": None
                    if area.entry_time_2 is None
                    else _time(area.entry_time_2),
                    "pre_arm_warning": _minutes(area.pre_arm_warning),
                    "patrol": _minutes(area.patrol),
                    "timer": self.timer(area.timer_program),
                    "options": [name for name in AREA_OPTIONS if getattr(area, name)],
                }
            rows.append(row)
        return rows

    def zone_rows(self) -> list[dict[str, Any]]:
        records = zone_records(self.config)
        terminals = terminal_records(self.config)
        rows = []
        for zone in self.zones:
            number = zone.number
            imported = number in self.imported[CONF_ZONES]
            sensor = self.entities.get(f"zone_{number}")
            row: dict[str, Any] = {
                "number": number,
                "label": _label(self.zone_labels, number),
                "areas": list(zone.areas),
                "imported": imported,
                "entity": self.entity(f"zone_{number}"),
                "shown_as": None if sensor is None else sensor.device_class,
            }
            if records is not None and terminals is not None:
                record = records[number - 1]
                terminal = terminals[zone.terminal or 0]
                kind = terminal.sensor_kind
                row |= {
                    "type": value_key(record.zone_type),
                    "balancing": value_key(terminal.balancing),
                    "sensor": kind.value,
                    "terminal": (zone.terminal or 0) + 1,
                    "second_zone": zone.second_zone,
                    "where": self.where(zone.slot),
                    "alarm_cycles": record.alarm_cycles,
                    "pulse_duration": _duration(record.alarm_pulse_duration)
                    if kind is SensorKind.GENERIC
                    else None,
                    "shock_sensitivity": record.shock_sensitivity
                    if kind is SensorKind.SHOCK
                    else None,
                    "pulse_count": record.pulse_count,
                    "pulse_window": _time(record.pulse_window_time),
                    "options": [name for name, on in record.flags.items() if on],
                }
                unbypassable = record.unbypassable
            else:
                unbypassable = False
            row["bypass"] = self.bypass(zone, imported, unbypassable)
            rows.append(row)
        return rows

    def bypass(
        self, zone: StoredZone, imported: bool, unbypassable: bool
    ) -> dict[str, Any]:
        """The zone's bypass switch, or why it has none (or why the panel
        refuses it)."""
        entity = self.entity(f"zone_enabled_switch_{zone.number}")
        reason = None
        if unbypassable:
            reason = BYPASS_UNBYPASSABLE
        elif not imported:
            reason = BYPASS_NOT_IMPORTED
        elif zone.slot is None:
            reason = BYPASS_NO_SLOT
        elif entity is None:
            reason = BYPASS_DISABLED
        return {"entity": entity, "reason": reason}

    def scenario_rows(self) -> list[dict[str, Any]]:
        labels = scenario_names(self.config)
        imported = self.imported[CONF_SCENARIOS]
        listed = self._programmed_scenarios() | imported
        outputs = scenario_outputs(self.config)
        mapped: dict[int, list[str]] = {}
        for key, number in mapped_scenarios(self.options).items():
            mapped.setdefault(number, []).append(key.removeprefix(MAPPING_PREFIX))
        rows = []
        for number in sorted(listed):
            button = self.entity(f"scenario_button_{number - 1}")
            reason = None
            if number not in imported:
                reason = NO_BUTTON_NOT_IMPORTED
            elif not code_may_activate(self.config, number):
                reason = NO_BUTTON_USER_CODE
            elif button is None:
                reason = NO_BUTTON_DISABLED
            rows.append(
                {
                    "number": number,
                    "label": _label(labels, number),
                    "actions": scenario_actions(self.config, number),
                    "output": self.output_ref(outputs.get(number)),
                    "imported": number in imported,
                    "button": button,
                    "no_button": reason,
                    "active": self.entity(f"scenario_{number - 1}_active_bs"),
                    "modes": mapped.get(number, []),
                }
            )
        return rows

    def output_ref(self, ref: OutputRef | None) -> dict[str, Any] | None:
        if ref is None:
            return None
        # Only a siren has no number
        if ref.kind is OutputRefKind.SIREN or ref.number is None:
            return {"kind": ref.kind.value, "number": None, "label": ""}
        return {
            "kind": ref.kind.value,
            "number": ref.number,
            "label": self.output_label(ref.number),
        }

    def output_label(self, number: int) -> str:
        for item in self.outputs:
            if item.number == number:
                return item.name.strip()
        # A terminal output that cannot be switched: its terminal's label
        return _label(self.zone_labels, number)

    def output_rows(self) -> list[dict[str, Any]]:
        mask = stored_output_mask(self.config)
        slots = physical_map(self.config)
        rows = []
        for item in self.outputs:
            config = item.config
            time = config.monostable_time
            slot = (
                slots.slot_of(item.terminal)
                if slots is not None and item.terminal is not None
                else None
            )
            rows.append(
                {
                    "number": item.number,
                    "fixed": item.fixed,
                    "label": item.name.strip(),
                    "kind": config.kind.value,
                    "monostable_time": None if time is None else _time(time),
                    "home_automation": item.home_automation,
                    "options": [name for name in OUTPUT_OPTIONS if config.flags[name]],
                    "may_switch": self.may_switch(item, mask),
                    "switchable": item.address is not None,
                    "where": self.where(slot),
                    "imported": item.number in self.imported[CONF_OUTPUTS],
                    "entity": self.entity(item.unique_suffix),
                }
            )
        return rows

    @staticmethod
    def may_switch(
        item: OutputItem, mask: tuple[frozenset[int], frozenset[int]] | None
    ) -> bool | None:
        if mask is None:
            return None
        terminals, fixed = mask
        return item.terminal in terminals or item.fixed in fixed

    def devices(self) -> dict[str, Any]:
        enabled = peripherals(self.config)
        thermostats = {
            keypad + 1 for keypad in selected_keypads(self.options, self.config)
        }
        zones_on: dict[tuple[str, int], list[int]] = {}
        for zone in self.zones:
            where = self.where(zone.slot)
            if where is not None and where["device"] is not None:
                zones_on.setdefault((where["board"], where["device"]), []).append(
                    zone.number
                )
        outputs_on: dict[int, list[int]] = {}
        for row in self.output_rows():
            where = row["where"]
            if where is not None and where["board"] == TerminalBoard.EXPANDER.value:
                outputs_on.setdefault(where["device"], []).append(row["number"])

        def listed(kind: str, names: list[str]) -> list[dict[str, Any]]:
            numbers = [] if enabled is None else getattr(enabled, kind)
            return [
                {"number": index + 1, "label": _label(names, index + 1)}
                for index in numbers
            ]

        def labelled(kind: str) -> list[dict[str, Any]]:
            names = name_table(self.config, kind)
            return [
                {"number": number, "label": label.strip()}
                for number, label in enumerate(names, start=1)
                if label.strip()
            ]

        keypads = [
            item
            | {
                "thermostat": self.entity(f"thermostat_{item['number']}"),
                "thermostat_imported": item["number"] in thermostats,
                "zones": zones_on.get(("keypad", item["number"]), []),
            }
            for item in listed("keypads", self.keypad_labels)
        ]
        expanders = [
            item
            | {
                "zones": zones_on.get(("expander", item["number"]), []),
                "outputs": outputs_on.get(item["number"], []),
            }
            for item in listed("expanders", self.expander_labels)
        ]
        return {
            "known": enabled is not None,
            "keypads": keypads,
            "readers": listed("readers", name_table(self.config, "readers")),
            "keys": labelled("keys"),
            "expanders": expanders,
            "sirens": listed("sirens", name_table(self.config, "sirens")),
            "timers": self.timers(),
            # By name only: the numbers are never read
            "phone_numbers": labelled("phone_numbers"),
            "modules": {
                "gsm": None if enabled is None else enabled.gsm_module,
                "power": None if enabled is None else enabled.power_module,
            },
        }

    def timers(self) -> list[dict[str, Any]]:
        """The timers with a label or in use: the areas each arms and
        disarms, and whether the user code works only while it is on."""
        names = name_table(self.config, "timers")
        records = area_records(self.config) or []
        areas_of: dict[int, list[int]] = {}
        for number, area in enumerate(records, start=1):
            if area.timer_program is not None:
                areas_of.setdefault(area.timer_program, []).append(number)
        code_timer = None if self.code is None else self.code.enabling_timer
        numbers = {n for n, label in enumerate(names, start=1) if label.strip()}
        numbers |= set(areas_of)
        if code_timer is not None:
            numbers.add(code_timer)
        return [
            {
                "number": number,
                "label": _label(names, number),
                "areas": areas_of.get(number, []),
                "user_code": number == code_timer,
            }
            for number in sorted(numbers)
        ]
