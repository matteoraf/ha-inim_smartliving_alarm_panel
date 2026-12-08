"""The integration's repair issues: one place that raises and clears them.

Each issue belongs to one entry: its ID is the issue key followed by the
entry ID, and its texts start with the entry's title. Issues name no
entity IDs, labels or addresses: Home Assistant adds them to the
diagnostics download. The fix flows are in repairs.py.
"""

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er, issue_registry as ir

from .api import SmartLivingPanel
from .const import CONF_OUTPUTS, DATA_INITIAL_PANEL_CONFIG, DOMAIN
from .protocol.errors import UnsupportedPanelError
from .protocol.model import model_for
from .selection import available_outputs, code_may_activate, item_of_unique_id
from .stored_config import stored_model, stored_output_mask, stored_zones

UNSUPPORTED_PANEL = "unsupported_panel"
CONFIGURATION_CHANGED = "configuration_changed"
PANEL_CLOCK = "panel_clock"
LEFTOVER_ENTITIES = "leftover_entities"
# Zones bypassed to arm that the panel refused to include again on disarm
# (raised by bypass_memory)
ZONES_STILL_BYPASSED = "zones_still_bypassed"
# A restricted user listed in the options no longer exists (raised by ha_code)
RESTRICTED_USER_REMOVED = "restricted_user_removed"
# Every issue an entry may have
ISSUES = (
    UNSUPPORTED_PANEL,
    CONFIGURATION_CHANGED,
    PANEL_CLOCK,
    LEFTOVER_ENTITIES,
    ZONES_STILL_BYPASSED,
    RESTRICTED_USER_REMOVED,
)

# What the fix flows read from an issue: the entry it belongs to
ENTRY_ID = "entry_id"

# Unique ID suffixes of the zone entities, before the 1-based zone number
_ZONE_ENTITY_PREFIXES = (
    "_zone_",
    "_zone_triggered_",
    "_zone_tamper_",
    "_zone_enabled_switch_",
)
# Unique ID suffix of a scenario button, before the 0-based scenario number
_SCENARIO_BUTTON_PREFIX = "_scenario_button_"


def issue_id(key: str, entry_id: str) -> str:
    """An entry's issue ID."""
    return f"{key}_{entry_id}"


@callback
def async_clear(hass: HomeAssistant, entry: ConfigEntry, key: str) -> None:
    """Remove one of the entry's issues, if raised."""
    ir.async_delete_issue(hass, DOMAIN, issue_id(key, entry.entry_id))


@callback
def async_remove_entry_issues(hass: HomeAssistant, entry_id: str) -> None:
    """Remove every issue of an entry (the entry is being removed)."""
    for key in ISSUES:
        ir.async_delete_issue(hass, DOMAIN, issue_id(key, entry_id))


@callback
def active_issues(hass: HomeAssistant, entry_id: str) -> list[dict[str, str | None]]:
    """The entry's raised issues: key, text key and when, for a report."""
    registry = ir.async_get(hass)
    found = []
    for key in ISSUES:
        issue = registry.async_get_issue(DOMAIN, issue_id(key, entry_id))
        if issue is None or issue.dismissed_version is not None:
            continue
        found.append(
            {
                "issue": key,
                "text": issue.translation_key,
                "created": issue.created.isoformat(timespec="seconds"),
            }
        )
    return found


# ------------------------------------------------------- unsupported panel


@callback
def async_report_unsupported_panel(
    hass: HomeAssistant, entry: ConfigEntry, panel: SmartLivingPanel
) -> None:
    """A repair issue while the panel has no profile of its own.

    Such a panel (firmware 5.0x, another model) set up earlier keeps running
    with the fallback layout, so its names, zones and scenarios may be
    wrong. The issue goes away once the panel is supported.
    """
    try:
        firmware = panel.firmware
    except RuntimeError:  # not identified (no successful read)
        return
    try:
        model_for(firmware)
    except UnsupportedPanelError:
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id(UNSUPPORTED_PANEL, entry.entry_id),
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="unsupported_panel",
            translation_placeholders={"title": entry.title, "panel": firmware.text},
        )
    else:
        async_clear(hass, entry, UNSUPPORTED_PANEL)


# --------------------------------------------------- configuration changed


@callback
def async_report_configuration_changed(
    hass: HomeAssistant, entry: ConfigEntry, changes: str
) -> None:
    """The panel's programming differs from the stored configuration.

    changes names the parts that differ, in Home Assistant's language. The
    issue stays across restarts until a configuration is stored.
    """
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id(CONFIGURATION_CHANGED, entry.entry_id),
        is_fixable=True,
        is_persistent=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key="configuration_changed",
        translation_placeholders={"title": entry.title, "changes": changes},
        data={ENTRY_ID: entry.entry_id},
    )


# ------------------------------------------------------------- panel clock


@callback
def async_report_panel_clock(
    hass: HomeAssistant, entry: ConfigEntry, *, behind: bool, offset: str
) -> None:
    """The panel's clock is off by offset (a text such as "12 min").

    The issue stays across restarts until the panel logs an event at the
    right time.
    """
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id(PANEL_CLOCK, entry.entry_id),
        is_fixable=False,
        is_persistent=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key="panel_clock_behind" if behind else "panel_clock_ahead",
        translation_placeholders={"title": entry.title, "offset": offset},
    )


# --------------------------------------------------------- leftover entities


def leftover_entities(hass: HomeAssistant, entry: ConfigEntry) -> list[str]:
    """The entities that are no longer created or updated, sorted.

    Those of zone numbers that are not zones on the panel (unused or output
    terminals, second zones of terminals that are not double), created by
    earlier versions; the buttons of scenarios that change none of the user
    code's areas; and those of outputs the user code may no longer switch.
    """
    config = entry.data.get(DATA_INITIAL_PANEL_CONFIG) or {}
    not_zones = {zone.number for zone in stored_zones(config) if not zone.exists}
    # Without the stored output mask no output is offered: none is left over
    outputs = (
        set(available_outputs(config))
        if stored_output_mask(config) is not None
        else None
    )
    model = stored_model(config)
    terminals = model.terminals if model is not None else None
    leftovers = []
    for entity in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id):
        suffix = entity.unique_id.removeprefix(entry.entry_id)
        if suffix == entity.unique_id:
            continue
        if _is_zone_leftover(suffix, not_zones):
            leftovers.append(entity.entity_id)
            continue
        scenario = suffix.removeprefix(_SCENARIO_BUTTON_PREFIX)
        if scenario != suffix and scenario.isdigit():
            if not code_may_activate(config, int(scenario) + 1):
                leftovers.append(entity.entity_id)
            continue
        item = item_of_unique_id(entry.entry_id, entity.unique_id, terminals)
        if (
            outputs is not None
            and item is not None
            and item[0] == CONF_OUTPUTS
            and item[1] not in outputs
        ):
            leftovers.append(entity.entity_id)
    return sorted(leftovers)


def _is_zone_leftover(suffix: str, not_zones: set[int]) -> bool:
    """Whether a unique ID suffix is a zone entity's of a number not a zone."""
    for prefix in _ZONE_ENTITY_PREFIXES:
        number = suffix.removeprefix(prefix)
        if number != suffix and number.isdigit() and int(number) in not_zones:
            return True
    return False


@callback
def async_report_leftover_entities(
    hass: HomeAssistant, entry: ConfigEntry, count: int
) -> None:
    """Entities no longer created or updated, which the fix flow removes."""
    if not count:
        async_clear(hass, entry, LEFTOVER_ENTITIES)
        return
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id(LEFTOVER_ENTITIES, entry.entry_id),
        is_fixable=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key="leftover_entities",
        translation_placeholders={"title": entry.title, "count": str(count)},
        data={ENTRY_ID: entry.entry_id},
    )


# --------------------------------------------------- restricted user removed


@callback
def async_report_restricted_users_removed(
    hass: HomeAssistant, entry: ConfigEntry, count: int
) -> None:
    """Listed restricted users that no longer exist; cleared at 0.

    Saving the Restricted users options drops them (the form lists only
    existing users), and the entry's reload clears the issue.
    """
    if not count:
        async_clear(hass, entry, RESTRICTED_USER_REMOVED)
        return
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id(RESTRICTED_USER_REMOVED, entry.entry_id),
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key=RESTRICTED_USER_REMOVED,
        translation_placeholders={"title": entry.title, "count": str(count)},
    )
