"""The Inim Alarm integration."""

import logging

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.typing import ConfigType

from . import ha_code, issues
from .api import PANEL_ERRORS, SmartLivingPanel, create_panel
from .bypass_memory import BypassMemory, async_remove_storage
from .config_check import async_configuration_stored, async_forget_entry
from .const import (
    BOARD_SMARTLAN_SI,
    CONF_BOARD,
    CONF_HOST,
    CONF_LIMIT_AREAS,
    CONF_LIMIT_SCENARIOS,
    CONF_LIMIT_ZONES,
    CONF_PASSWORD,
    CONF_PIN,
    CONF_POLLING_INTERVAL,
    CONF_PORT,
    CONF_READER_NAMES,
    CONF_THERMOSTATS,
    CONF_USERNAME,
    DATA_BYPASS_MEMORY,
    DATA_COORDINATOR,
    DATA_INITIAL_PANEL_CONFIG,
    DATA_PANEL,
    DATA_SETUP_OPTIONS,
    DOMAIN,
    PLATFORMS,
)
from .coordinator import InimDataUpdateCoordinator
from .frontend import (
    async_register_frontend,
    async_register_page,
    async_remove_page_if_unused,
)
from .panel_config import (
    PanelConfigError,
    PanelUnreachable,
    async_fetch_panel_configuration,
)
from .report_state import async_drop_report_state
from .selection import (
    available_thermostats,
    item_of_unique_id,
    migrated_selection,
    panel_config,
    unselected_items,
)
from .services import (
    async_forget_action_descriptions,
    async_register_services,
    async_update_action_descriptions,
)
from .stored_config import (
    migrate_v1,
    missing_blocks,
    stored_layout_fits,
    stored_model,
)
from .thermostats import first_selection, keypads_to_check, thermostats_signal
from .user_code import log_user_code_limits
from .websocket_api import async_register_websocket_commands

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

_LIMIT_KEYS = (CONF_LIMIT_AREAS, CONF_LIMIT_ZONES, CONF_LIMIT_SCENARIOS)
# The single polling interval's default, before the polling groups
_OLD_DEFAULT_POLLING_INTERVAL = 30


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the integration's actions, its websocket commands and its
    dashboard module."""
    async_register_services(hass)
    async_register_websocket_commands(hass)
    await async_register_frontend(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Inim Alarm from a config entry."""
    _LOGGER.info(
        "Setting up Inim Alarm integration for entry: %s (%s)",
        entry.title,
        entry.entry_id,
    )

    host = entry.data[CONF_HOST]
    port = entry.data[CONF_PORT]
    pin = entry.data[CONF_PIN]

    # One panel object per entry, holding one connection to the panel
    panel = create_panel(
        host,
        port,
        pin,
        board=entry.data.get(CONF_BOARD, BOARD_SMARTLAN_SI),
        username=entry.data.get(CONF_USERNAME, ""),
        password=entry.data.get(CONF_PASSWORD, ""),
    )

    # Create the custom coordinator instance
    coordinator_name = f"{DOMAIN} data ({entry.title})"
    coordinator = InimDataUpdateCoordinator(
        hass=hass,
        entry=entry,
        panel=panel,
        name=coordinator_name,
    )

    # Fetch initial data to ensure coordinator has data before entities are set up.
    # This also serves as a connection test on startup for the coordinator's update loop.
    _LOGGER.debug(
        "(%s) Performing initial data refresh for coordinator...", entry.title
    )
    # Until the platforms are set up, any failure closes the panel's
    # connection: the board may accept only one
    try:
        await coordinator.async_config_entry_first_refresh()
        stored = await _reread_configuration_if_outdated(hass, entry, panel)
        issues.async_report_unsupported_panel(hass, entry, panel)
        _check_pin(hass, entry, coordinator)
        _remove_entities_not_imported(hass, entry)

        # Zones bypassed to arm, included again on disarm
        bypass_memory = BypassMemory(hass, entry, coordinator, panel)
        await bypass_memory.async_load()

        # The panel and the coordinator for the platforms; the stored panel
        # configuration is in entry.data[DATA_INITIAL_PANEL_CONFIG]
        hass.data.setdefault(DOMAIN, {})
        hass.data[DOMAIN][entry.entry_id] = {
            DATA_PANEL: panel,
            DATA_COORDINATOR: coordinator,
            DATA_SETUP_OPTIONS: dict(entry.options),
            DATA_BYPASS_MEMORY: bypass_memory,
        }
        _LOGGER.debug("(%s) Forwarding setup to platforms: %s", entry.title, PLATFORMS)
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
        # The groups are read at their intervals from now on
        bypass_memory.async_start()
        entry.async_on_unload(bypass_memory.async_stop)
        coordinator.async_start_polling()
        coordinator.config_check.start(stored_at_setup=stored)
        if keypads_to_check(entry.options):
            entry.async_create_background_task(
                hass,
                _async_check_keypads(hass, entry, coordinator),
                f"{coordinator_name} keypad check",
            )
    except Exception:
        # Keep nothing of a failed setup: the panel's connection included
        await coordinator.async_stop_polling()
        if entry.entry_id in hass.data.get(DOMAIN, {}):
            hass.data[DOMAIN].pop(entry.entry_id)
            if not hass.data[DOMAIN]:
                hass.data.pop(DOMAIN)
        await panel.close()
        raise
    _report_leftover_entities(hass, entry)
    # Restricted users that no longer exist: a repair issue
    await ha_code.async_check_users(hass, entry)
    entry.async_on_unload(ha_code.async_watch_users(hass, entry))
    log_user_code_limits(entry.title, entry.options, panel_config(entry.data))
    await async_update_action_descriptions(hass)
    await async_register_page(hass)

    # Listen for option updates (e.g., if user changes polling intervals via UI)
    entry.async_on_unload(entry.add_update_listener(update_listener))
    # The diagnostics level and any report waiting for its readable download
    # do not outlive the entry: a reload starts at Redacted
    entry.async_on_unload(lambda: async_drop_report_state(hass, entry.entry_id))

    _LOGGER.info("Inim Alarm integration for %s set up successfully.", entry.title)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    _LOGGER.info("Unloading Inim Alarm integration for %s", entry.title)
    # This is called when an integration entry is removed from HA or HA is shutting down.
    # No scheduled read may reopen the connection once it is closed below
    entry_data = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    if entry_data is not None:
        await entry_data[DATA_COORDINATOR].async_stop_polling()
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        # Clean up data stored in hass.data
        if DOMAIN in hass.data and entry.entry_id in hass.data[DOMAIN]:
            entry_data = hass.data[DOMAIN].pop(entry.entry_id)
            await entry_data[DATA_PANEL].close()
            _LOGGER.debug("Cleaned up data for %s", entry.title)
        if not hass.data.get(DOMAIN):  # If no more entries for this domain
            hass.data.pop(DOMAIN, None)
            _LOGGER.debug("Cleaned up domain data for %s", DOMAIN)
        await async_update_action_descriptions(hass)
        async_forget_action_descriptions(hass)
        async_remove_page_if_unused(hass, entry.entry_id)
    else:
        _LOGGER.error("Failed to unload platforms for %s", entry.title)
        if entry_data is not None:
            entry_data[DATA_COORDINATOR].async_start_polling()
    return unload_ok


def _remove_entities_not_imported(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Remove the entities of areas, zones and scenarios not imported.

    Only items on the panel that the user left out: entities of zone numbers
    that are not zones are left to the warning below.
    """
    config = panel_config(entry.data)
    unselected = unselected_items(entry.options, config)
    model = stored_model(config)
    terminals = model.terminals if model is not None else None
    registry = er.async_get(hass)
    removed = []
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        item = item_of_unique_id(entry.entry_id, entity.unique_id, terminals)
        if item is not None and item[1] in unselected[item[0]]:
            registry.async_remove(entity.entity_id)
            removed.append(entity.entity_id)
    if removed:
        _LOGGER.info(
            "%s: removed the entities of areas, zones, scenarios and outputs "
            "that are not imported: %s",
            entry.title,
            ", ".join(sorted(removed)),
        )


def _check_pin(
    hass: HomeAssistant, entry: ConfigEntry, coordinator: InimDataUpdateCoordinator
) -> None:
    """Ask for the current PIN if the stored one matches no user code.

    The panel was identified by the first read, which looks the PIN up in
    the PIN table. The entry still loads: the status needs no PIN, only
    commands are refused.
    """
    coordinator.note_pin_check("setup")
    if not coordinator.panel.user_code_found:
        entry.async_start_reauth(hass)


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Remove the entry's repair issues and remembered zones with it."""
    issues.async_remove_entry_issues(hass, entry.entry_id)
    async_forget_entry(hass, entry.entry_id)
    await async_remove_storage(hass, entry.entry_id)


async def _reread_configuration_if_outdated(
    hass: HomeAssistant, entry: ConfigEntry, panel: SmartLivingPanel
) -> bool:
    """Read the configuration again if the stored one is incomplete or outdated.

    Called at every setup, but it only looks at the stored configuration:
    nothing is read from the panel unless a block is missing (a
    configuration stored by an earlier version, or a re-read that failed)
    or it was stored with another layout. The panel model is known from the
    first status read, and the stored terminal records and peripherals must
    have its lengths; they differ once for a panel that got its own profile
    (another model, or firmware 5.1) after it was set up with an earlier
    version, which read it with the SmartLiving 1050's firmware 6 addresses.
    Unique IDs do not change. If the re-read fails, setup goes on with the
    stored configuration and the check runs again at the next start.
    Whether the configuration was read and stored.
    """
    try:
        model = panel.model
    except RuntimeError:  # not identified (no successful read)
        return False
    config = entry.data.get(DATA_INITIAL_PANEL_CONFIG) or {}
    if not config:
        return False
    if not stored_layout_fits(config, model):
        _LOGGER.warning(
            "%s: the stored panel configuration does not fit the %s (it was "
            "read with another layout); reading it again from the panel",
            entry.title,
            model.name,
        )
    elif missing_blocks(config):
        _LOGGER.info(
            "%s: reading the panel configuration again for what is not stored "
            "yet (such as the names of user codes, keys and readers)",
            entry.title,
        )
    else:
        return False
    try:
        new_config = await async_fetch_panel_configuration(hass, panel)
    except (PanelUnreachable, PanelConfigError) as err:
        _LOGGER.error(
            "%s: cannot read the panel configuration again (%s); it is tried "
            "again at the next start, or use 'Re-read panel configuration'",
            entry.title,
            getattr(err, "detail", err),
        )
        return False
    async_configuration_stored(hass, entry)
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, DATA_INITIAL_PANEL_CONFIG: new_config}
    )
    _LOGGER.info("%s: panel configuration read again", entry.title)
    return True


def _report_leftover_entities(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Log the entities that are no longer created or updated, and raise a
    repair issue whose fix removes them.

    Such entities belong to zone numbers that are not zones on the panel
    (created by earlier versions), to scenarios that change none of the
    user code's areas, or to outputs the user code may no longer switch.
    They are not removed without the user's consent.
    """
    leftovers = issues.leftover_entities(hass, entry)
    if leftovers:
        _LOGGER.warning(
            "%s: these entities are no longer updated (terminals that are not "
            "zones on the panel, scenarios that change none of the user "
            "code's areas, outputs the user code may no longer switch); "
            "remove them from the repair in Settings > System > Repairs, or "
            "delete them in Settings > Devices & services > Entities: %s",
            entry.title,
            ", ".join(leftovers),
        )
    issues.async_report_leftover_entities(hass, entry, len(leftovers))


async def async_migrate_entry(hass: HomeAssistant, config_entry: ConfigEntry) -> bool:
    """Migrate an entry to the current version (2.2).

    1.2 adds the board type; every older entry uses SmartLAN/SI. 1.3 stored
    every zone number with its terminal type; nothing is left of it, as 2.1
    decodes the zones from the stored records. 1.4 replaces the counts of
    areas, zones and scenarios with lists of the items to import, which keep
    the same entities. 1.5 drops the reader names option: reader names are
    read from the panel. 2.1 keeps the panel configuration as the blocks
    read from the panel, without what was derived from them (no panel
    access); what the earlier versions did not keep is read again at setup.
    2.2 drops the single polling interval: the polling groups start on
    their defaults. A newer major version (from a later integration
    release) cannot be loaded.
    """
    version, minor = config_entry.version, config_entry.minor_version
    _LOGGER.debug("Checking migration of config entry version %s.%s", version, minor)
    if version > 2:
        _LOGGER.error(
            "Config entry version %s.%s is newer than this integration supports",
            version,
            minor,
        )
        return False
    if version == 1:
        _migrate_from_v1(hass, config_entry)
    if config_entry.minor_version < 2:
        interval = config_entry.options.get(
            CONF_POLLING_INTERVAL, config_entry.data.get(CONF_POLLING_INTERVAL)
        )
        if interval is not None and interval != _OLD_DEFAULT_POLLING_INTERVAL:
            _LOGGER.info(
                "%s: the polling interval of %s s is replaced by the polling "
                "groups' defaults; set them in the Polling options",
                config_entry.title,
                interval,
            )
        hass.config_entries.async_update_entry(
            config_entry,
            data={
                key: value
                for key, value in config_entry.data.items()
                if key != CONF_POLLING_INTERVAL
            },
            options={
                key: value
                for key, value in config_entry.options.items()
                if key != CONF_POLLING_INTERVAL
            },
            minor_version=2,
        )
        _LOGGER.info("Migrated config entry %s to version 2.2", config_entry.title)
    return True


def _migrate_from_v1(hass: HomeAssistant, config_entry: ConfigEntry) -> None:
    """Migrate a version 1 entry to 2.1 (see async_migrate_entry)."""
    if config_entry.minor_version < 2:
        hass.config_entries.async_update_entry(
            config_entry,
            data={**config_entry.data, CONF_BOARD: BOARD_SMARTLAN_SI},
            minor_version=2,
        )
        _LOGGER.info("Migrated config entry %s to version 1.2", config_entry.title)
    if config_entry.minor_version < 3:
        hass.config_entries.async_update_entry(config_entry, minor_version=3)
        _LOGGER.info("Migrated config entry %s to version 1.3", config_entry.title)
    if config_entry.minor_version < 4:
        selection = migrated_selection({**config_entry.data, **config_entry.options})
        options = {
            key: value
            for key, value in config_entry.options.items()
            if key not in _LIMIT_KEYS
        }
        data = {
            key: value
            for key, value in config_entry.data.items()
            if key not in _LIMIT_KEYS
        }
        hass.config_entries.async_update_entry(
            config_entry, data=data, options={**options, **selection}, minor_version=4
        )
        _LOGGER.info("Migrated config entry %s to version 1.4", config_entry.title)
    if config_entry.minor_version < 5:
        options = dict(config_entry.options)
        options.pop(CONF_READER_NAMES, None)
        hass.config_entries.async_update_entry(
            config_entry, options=options, minor_version=5
        )
        _LOGGER.info("Migrated config entry %s to version 1.5", config_entry.title)
    data = dict(config_entry.data)
    if DATA_INITIAL_PANEL_CONFIG in data:
        data[DATA_INITIAL_PANEL_CONFIG] = migrate_v1(
            data[DATA_INITIAL_PANEL_CONFIG] or {}
        )
    hass.config_entries.async_update_entry(
        config_entry, data=data, version=2, minor_version=1
    )
    _LOGGER.info("Migrated config entry %s to version 2.1", config_entry.title)


async def _async_check_keypads(
    hass: HomeAssistant, entry: ConfigEntry, coordinator: InimDataUpdateCoordinator
) -> None:
    """Select the thermostats of an entry whose keypads were never checked.

    Runs once, after setup: the keypads whose room temperature read answers
    are selected. Their entities are added without a reload (see
    update_listener). If the panel cannot be read now, the check runs
    again at the next start.
    """
    keypads = [number - 1 for number in available_thermostats(panel_config(entry.data))]
    try:
        found = await coordinator.async_probe_thermostats(keypads)
    except PANEL_ERRORS as err:
        _LOGGER.info(
            "%s: the keypads were not checked for a thermostat (%s); they are "
            "checked at the next start",
            entry.title,
            err,
        )
        return
    # Once the entry's setup has ended
    async with entry.setup_lock:
        if entry.state is not ConfigEntryState.LOADED or not keypads_to_check(
            entry.options  # chosen in the options meanwhile
        ):
            return
        _LOGGER.info(
            "%s: keypads with a thermostat: %s",
            entry.title,
            ", ".join(str(keypad + 1) for keypad in sorted(found)) or "none",
        )
        hass.config_entries.async_update_entry(
            entry,
            options={**entry.options, CONF_THERMOSTATS: sorted(k + 1 for k in found)},
        )


async def update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Handle options update.

    The entry's first thermostat selection (by the keypad check, or in the
    options) needs no reload: the thermostats' entities are added and their
    reads start.
    """
    data = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    if data is not None and first_selection(
        data.get(DATA_SETUP_OPTIONS), entry.options
    ):
        data[DATA_SETUP_OPTIONS] = dict(entry.options)
        data[DATA_COORDINATOR].async_thermostats_selected()
        async_dispatcher_send(hass, thermostats_signal(entry.entry_id))
        return
    _LOGGER.info(
        "Inim Alarm configuration options updated for %s, reloading entry to apply changes.",
        entry.title,
    )
    # This is called when options (e.g., polling intervals, scenario mappings) are changed via UI.
    # Reload the entry to apply the new options.
    await hass.config_entries.async_reload(entry.entry_id)
