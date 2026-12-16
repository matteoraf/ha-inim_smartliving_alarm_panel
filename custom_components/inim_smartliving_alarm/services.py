"""The integration's actions: their schemas, handlers and descriptions."""

import copy
import logging
from pathlib import Path
from typing import Any

from homeassistant.components.alarm_control_panel import (
    DOMAIN as ALARM_CONTROL_PANEL_DOMAIN,
)
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import ATTR_CONFIG_ENTRY_ID
from homeassistant.core import Context, HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.service import (
    async_extract_entity_ids,
    async_register_admin_service,
    async_set_service_schema,
)
from homeassistant.util.yaml import load_yaml_dict
import voluptuous as vol

from .api import SmartLivingPanel
from .attribute_values import ARM_MODE_TEXT
from .card_readiness import shared_not_ready
from .const import (
    ATTR_AREA_MODES,
    ATTR_AREAS,
    ATTR_BYPASS_NOT_READY,
    ATTR_CODE,
    ATTR_FORCE_ARM,
    ATTR_MODE,
    ATTR_SCENARIO,
    CONF_AREAS,
    CONF_SCENARIOS,
    CONF_ZONES,
    DATA_ALARM_PANEL,
    DATA_COORDINATOR,
    DATA_PANEL,
    DOMAIN,
    SERVICE_ACTIVATE_SCENARIO,
    SERVICE_ALARM_RESET,
    SERVICE_ARM_AREA,
    SERVICE_REREAD_PANEL_CONFIGURATION,
)
from .errors import CodeError, InimCommandError, async_send_command, check_operable
from .ha_code import (
    Guard,
    async_check,
    guards_for_modes,
    guards_for_scenario,
    zone_in_armed_area,
)
from .panel_config import async_reread_panel_configuration
from .protocol.commands import ArmMode
from .readiness import async_arm
from .selection import (
    is_disarm_scenario,
    operable_areas,
    operable_scenarios,
    panel_config,
    selected,
)
from .stored_config import area_label, scenario_label, zone_label, zones_to_create
from .utils import async_activate_scenario

_LOGGER = logging.getLogger(__name__)

# Where the action descriptions from services.yaml are kept (hass.data)
ACTION_DESCRIPTIONS = f"{DOMAIN}_action_descriptions"

# Where a command came from, as the wrong code log line and event name it
SOURCE_ACTION = "action"

REREAD_PANEL_CONFIGURATION_SCHEMA = vol.Schema(
    {vol.Required(ATTR_CONFIG_ENTRY_ID): cv.string}
)


# The arm_area action's modes: "total", "partial", "instant", "disarm"
ARM_AREA_MODES = {
    text: mode for mode, text in ARM_MODE_TEXT.items() if mode != ArmMode.KEEP
}


def _one_way_to_arm(data: dict[str, Any]) -> dict[str, Any]:
    """Areas with one mode, or a mode per area; force or bypass, not both."""
    if ATTR_AREA_MODES in data:
        if ATTR_AREAS in data or ATTR_MODE in data:
            raise vol.Invalid("give either areas and mode, or area_modes")
    elif ATTR_AREAS not in data or ATTR_MODE not in data:
        raise vol.Invalid("give areas and mode, or area_modes")
    return _force_or_bypass(data)


def _force_or_bypass(data: dict[str, Any]) -> dict[str, Any]:
    """force and bypass_not_ready can't both be on."""
    if data[ATTR_FORCE_ARM] and data[ATTR_BYPASS_NOT_READY]:
        raise vol.Invalid("give force or bypass_not_ready, not both")
    return data


_AREA_NUMBER = vol.All(vol.Coerce(int), vol.Range(min=1))

ARM_AREA_SCHEMA = vol.All(
    vol.Schema(
        {
            vol.Required(ATTR_CONFIG_ENTRY_ID): cv.string,
            vol.Optional(ATTR_AREAS): vol.All(
                cv.ensure_list, [_AREA_NUMBER], vol.Length(min=1)
            ),
            vol.Optional(ATTR_MODE): vol.In(list(ARM_AREA_MODES)),
            vol.Optional(ATTR_AREA_MODES): vol.All(
                {_AREA_NUMBER: vol.In(list(ARM_AREA_MODES))}, vol.Length(min=1)
            ),
            vol.Optional(ATTR_FORCE_ARM, default=False): cv.boolean,
            vol.Optional(ATTR_BYPASS_NOT_READY, default=False): cv.boolean,
            # Needed only from a restricted user (see ha_code)
            vol.Optional(ATTR_CODE): cv.string,
        }
    ),
    _one_way_to_arm,
)

ACTIVATE_SCENARIO_SCHEMA = vol.All(
    vol.Schema(
        {
            vol.Required(ATTR_CONFIG_ENTRY_ID): cv.string,
            vol.Required(ATTR_SCENARIO): vol.All(vol.Coerce(int), vol.Range(min=1)),
            vol.Optional(ATTR_FORCE_ARM, default=False): cv.boolean,
            vol.Optional(ATTR_BYPASS_NOT_READY, default=False): cv.boolean,
            vol.Optional(ATTR_CODE): cv.string,
        }
    ),
    _force_or_bypass,
)

ALARM_RESET_SCHEMA = cv.make_entity_service_schema({vol.Optional(ATTR_CODE): cv.string})


def _loaded_entry(
    hass: HomeAssistant, entry_id: str, not_loaded_key: str
) -> ConfigEntry:
    """The integration's entry with this ID; it must be loaded."""
    entry = hass.config_entries.async_get_entry(entry_id)
    if entry is None or entry.domain != DOMAIN:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="entry_not_found",
            translation_placeholders={"entry_id": entry_id},
        )
    if entry.state is not ConfigEntryState.LOADED:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key=not_loaded_key,
            translation_placeholders={"title": entry.title},
        )
    return entry


@callback
def async_register_services(hass: HomeAssistant) -> None:
    """Register the integration's actions."""

    async def async_reread_service(call: ServiceCall) -> None:
        """Read the panel configuration of one entry again and reload it."""
        entry = _loaded_entry(hass, call.data[ATTR_CONFIG_ENTRY_ID], "entry_not_loaded")
        await async_reread_panel_configuration(hass, entry)

    async def async_arm_area_service(call: ServiceCall) -> None:
        """Arm or disarm one or more areas of one panel in a single command."""
        entry = _loaded_entry(
            hass, call.data[ATTR_CONFIG_ENTRY_ID], "entry_not_loaded_command"
        )
        modes: dict[int, ArmMode]
        if ATTR_AREA_MODES in call.data:
            modes = {
                area: ARM_AREA_MODES[text]
                for area, text in call.data[ATTR_AREA_MODES].items()
            }
        else:
            modes = dict.fromkeys(
                call.data[ATTR_AREAS], ARM_AREA_MODES[call.data[ATTR_MODE]]
            )
        await async_arm_areas(
            hass,
            entry,
            modes,
            force=call.data[ATTR_FORCE_ARM],
            bypass_not_ready=call.data[ATTR_BYPASS_NOT_READY],
            context=call.context,
            code=call.data.get(ATTR_CODE),
            source=SOURCE_ACTION,
        )

    async def async_activate_scenario_service(call: ServiceCall) -> None:
        """Activate one imported scenario of one panel."""
        entry = _loaded_entry(
            hass, call.data[ATTR_CONFIG_ENTRY_ID], "entry_not_loaded_command"
        )
        await async_activate_imported_scenario(
            hass,
            entry,
            call.data[ATTR_SCENARIO],
            force=call.data[ATTR_FORCE_ARM],
            bypass_not_ready=call.data[ATTR_BYPASS_NOT_READY],
            context=call.context,
            code=call.data.get(ATTR_CODE),
            source=SOURCE_ACTION,
        )

    async def async_alarm_reset_service(call: ServiceCall) -> None:
        """Reset the alarm and tamper memories of the targeted panels' areas."""
        registry = er.async_get(hass)
        # Failures are raised once every targeted panel has been tried
        failures: list[HomeAssistantError] = []
        for entity_id in sorted(await async_extract_entity_ids(call)):
            registered = registry.async_get(entity_id)
            if (
                registered is None
                or registered.platform != DOMAIN
                or registered.domain != ALARM_CONTROL_PANEL_DOMAIN
                or registered.config_entry_id is None
            ):
                continue
            try:
                entry = _loaded_entry(
                    hass, registered.config_entry_id, "entry_not_loaded_command"
                )
            except ServiceValidationError as err:
                failures.append(err)
                continue
            alarm_panel = hass.data[DOMAIN][entry.entry_id].get(DATA_ALARM_PANEL)
            if alarm_panel is None:
                continue
            try:
                await async_check(
                    hass,
                    entry,
                    call.context,
                    call.data.get(ATTR_CODE),
                    {Guard.ALARM_RESET},
                    target=entry.title,
                    source=SOURCE_ACTION,
                )
                await alarm_panel.async_reset_memories()
            except (CodeError, InimCommandError) as err:
                failures.append(err)
        if failures:
            raise failures[0]

    hass.services.async_register(
        DOMAIN,
        SERVICE_ALARM_RESET,
        async_alarm_reset_service,
        schema=ALARM_RESET_SCHEMA,
    )
    # Re-reading reloads the entry: only administrators may run it
    async_register_admin_service(
        hass,
        DOMAIN,
        SERVICE_REREAD_PANEL_CONFIGURATION,
        async_reread_service,
        schema=REREAD_PANEL_CONFIGURATION_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN, SERVICE_ARM_AREA, async_arm_area_service, schema=ARM_AREA_SCHEMA
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_ACTIVATE_SCENARIO,
        async_activate_scenario_service,
        schema=ACTIVATE_SCENARIO_SCHEMA,
    )


# ------------------------------------- commands of the actions and the cards


async def async_arm_areas(
    hass: HomeAssistant,
    entry: ConfigEntry,
    modes: dict[int, ArmMode],
    *,
    force: bool,
    bypass_not_ready: bool,
    context: Context | None,
    code: str | None,
    source: str,
) -> None:
    """Arm or disarm imported areas of a loaded entry in a single command.

    A restricted user's code is checked first (see ha_code), then that the
    user code may operate the areas; arming checks the zones.
    """
    panel: SmartLivingPanel = hass.data[DOMAIN][entry.entry_id][DATA_PANEL]
    areas = sorted(modes)
    config = panel_config(entry.data)
    imported = selected(entry.options, config, CONF_AREAS)
    if missing := [area for area in areas if area not in imported]:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="area_not_imported",
            translation_placeholders={
                "areas": ", ".join(str(area) for area in missing),
                "title": entry.title,
            },
        )
    target = ", ".join(area_label(config, area) for area in areas)
    await async_check(
        hass,
        entry,
        context,
        code,
        guards_for_modes(modes.values()),
        target=target,
        source=source,
    )
    user_code = panel.user_code
    if outside := [
        area
        for area in areas
        if user_code is not None and not user_code.may_operate(area)
    ]:
        check_operable(
            panel,
            config,
            ", ".join(area_label(config, area) for area in outside),
            areas=outside,
        )
    _LOGGER.info(
        "arm_area: %s",
        ", ".join(f"{area} -> {ARM_MODE_TEXT[modes[area]]}" for area in areas),
    )
    # Arming checks the zones first; disarming is never checked
    # Zones of two or more areas armed together: no single area's read
    # lists them
    coordinator = hass.data[DOMAIN][entry.entry_id][DATA_COORDINATOR]
    shared = shared_not_ready(
        config,
        coordinator.data.status if coordinator.data is not None else None,
        modes,
    )
    await async_arm(
        hass,
        entry,
        lambda check: panel.arm_areas(modes, on_not_ready=check, also_not_ready=shared),
        target,
        force=force,
        bypass_not_ready=bypass_not_ready,
        instant_areas=frozenset(
            area for area, mode in modes.items() if mode == ArmMode.INSTANT
        ),
    )
    await coordinator.async_request_refresh()


async def async_activate_imported_scenario(
    hass: HomeAssistant,
    entry: ConfigEntry,
    number: int,
    *,
    force: bool,
    bypass_not_ready: bool,
    context: Context | None,
    code: str | None,
    source: str,
) -> None:
    """Activate one imported scenario (1-based) of a loaded entry.

    A restricted user's code is checked first (see ha_code); a refusal
    there is not an activation failure (no notification, no event).
    """
    config = panel_config(entry.data)
    if number not in selected(entry.options, config, CONF_SCENARIOS):
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="scenario_not_imported",
            translation_placeholders={
                "scenario": str(number),
                "title": entry.title,
            },
        )
    label = scenario_label(config, number)
    await async_check(
        hass,
        entry,
        context,
        code,
        guards_for_scenario(config, number),
        target=label,
        source=source,
    )
    data = hass.data[DOMAIN][entry.entry_id]
    await async_activate_scenario(
        hass,
        entry,
        data[DATA_COORDINATOR],
        data[DATA_PANEL],
        config,
        f"{entry.entry_id}_activate_scenario_action",
        entry.title,
        number - 1,
        f"activate scenario '{label}'",
        is_disarm_scenario=is_disarm_scenario(config, number),
        action_key="activate_scenario",
        force=force,
        bypass_not_ready=bypass_not_ready,
    )


async def async_stop_sirens(
    hass: HomeAssistant,
    entry: ConfigEntry,
    *,
    context: Context | None,
    code: str | None,
    source: str,
) -> None:
    """Stop the sirens (reset the alarm of the user code's areas), as the
    Stop sirens button does; a restricted user's code is checked first."""
    await async_check(
        hass,
        entry,
        context,
        code,
        {Guard.STOP_SIRENS},
        target=entry.title,
        source=source,
    )
    data = hass.data[DOMAIN][entry.entry_id]
    try:
        await async_send_command(data[DATA_PANEL].stop_sirens(), entry.title)
    finally:
        await data[DATA_COORDINATOR].async_request_refresh()


async def async_bypass_zone(
    hass: HomeAssistant,
    entry: ConfigEntry,
    number: int,
    *,
    context: Context | None,
    code: str | None,
    source: str,
) -> None:
    """Bypass an imported zone (1-based) that has an Included switch, as
    turning that switch off does.

    A restricted user's code is checked first while one of the zone's areas
    is armed.
    """
    config = panel_config(entry.data)
    zone = next(
        (
            zone
            for zone in zones_to_create(
                config, selected(entry.options, config, CONF_ZONES)
            )
            if zone.number == number and zone.slot is not None
        ),
        None,
    )
    if zone is None or zone.slot is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="zone_not_imported",
            translation_placeholders={"zone": str(number), "title": entry.title},
        )
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator = data[DATA_COORDINATOR]
    status = coordinator.data.status if coordinator.data is not None else None
    label = zone_label(config, number)
    await async_check(
        hass,
        entry,
        context,
        code,
        {Guard.BYPASS} if zone_in_armed_area(config, status, number) else set(),
        target=label,
        source=source,
    )
    panel: SmartLivingPanel = data[DATA_PANEL]
    check_operable(panel, config, label, zone=number)
    await async_send_command(
        panel.bypass_zone(zone.slot, bypass=True, second_zone=zone.second_zone),
        label,
    )
    await coordinator.async_request_refresh()


async def async_update_action_descriptions(hass: HomeAssistant) -> None:
    """List the imported areas and scenarios of the loaded panels in the actions.

    The arm_area form offers only the imported areas the user code may
    operate and the activate_scenario form only the imported scenarios that
    change one of its areas, by their panel labels. The value of each choice is the number; with several panels, a
    number lists the item of each panel that imports it, with the panel's
    name. services.yaml holds the rest of the descriptions.
    """
    base = hass.data.get(ACTION_DESCRIPTIONS)
    if base is None:
        services = await hass.async_add_executor_job(
            load_yaml_dict, str(Path(__file__).parent / "services.yaml")
        )
        base = hass.data[ACTION_DESCRIPTIONS] = {
            SERVICE_ARM_AREA: services[SERVICE_ARM_AREA],
            SERVICE_ACTIVATE_SCENARIO: services[SERVICE_ACTIVATE_SCENARIO],
        }
    entries = [
        entry
        for entry_id in hass.data.get(DOMAIN, {})
        if (entry := hass.config_entries.async_get_entry(entry_id)) is not None
    ]
    for service, field, kind, label_of, operable in (
        (SERVICE_ARM_AREA, ATTR_AREAS, CONF_AREAS, area_label, operable_areas),
        (
            SERVICE_ACTIVATE_SCENARIO,
            ATTR_SCENARIO,
            CONF_SCENARIOS,
            scenario_label,
            operable_scenarios,
        ),
    ):
        labels: dict[int, list[str]] = {}
        for entry in entries:
            config = panel_config(entry.data)
            for number in operable(config, selected(entry.options, config, kind)):
                label = label_of(config, number)
                if len(entries) > 1:
                    label = f"{label} ({entry.title})"
                labels.setdefault(number, []).append(label)
        description: dict[str, Any] = copy.deepcopy(base[service])
        description["fields"][field]["selector"]["select"]["options"] = [
            {"value": str(number), "label": ", ".join(names)}
            for number, names in sorted(labels.items())
        ]
        async_set_service_schema(hass, DOMAIN, service, description)


@callback
def async_forget_action_descriptions(hass: HomeAssistant) -> None:
    """Drop the kept descriptions once no panel is loaded."""
    if DOMAIN not in hass.data:
        hass.data.pop(ACTION_DESCRIPTIONS, None)
