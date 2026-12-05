"""The user code the PIN belongs to, by name: shown, never the PIN itself.

The panel is checked for it whenever the integration connects; the names
come from the stored configuration. Commands for areas, zones and
scenarios the code may not operate are refused here, before anything is
sent: the panel would refuse them too (errors.check_operable raises).
"""

from collections.abc import Collection, Mapping
from dataclasses import dataclass
import logging
from typing import Any

from .api import SmartLivingPanel
from .const import CONF_AREAS, CONF_SCENARIOS, CONF_ZONES
from .protocol.config import UserCode
from .selection import code_may_activate, output_items, selected
from .stored_config import (
    area_label,
    name_table,
    scenario_area_modes,
    stored_user_code,
    stored_zone,
    zone_records,
)

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class UserCodeInfo:
    """Name, 1-based number, areas, type, timer and outputs of a user code."""

    name: str
    number: int
    areas: list[str]
    code_type: str | None
    timer: str | None = None  # the timer the code works with only while on
    outputs: list[str] | None = None  # the outputs it may switch, by name


def _code_name(config: Mapping[str, Any], index: int) -> str:
    names = name_table(config, "codes")
    return (names[index] if index < len(names) else "") or f"Code {index + 1}"


def timer_name(config: Mapping[str, Any], timer: int) -> str:
    """The panel's label of a timer (1-based), or "Timer N" if it has none."""
    names = name_table(config, "timers")
    return (names[timer - 1] if 0 < timer <= len(names) else "") or f"Timer {timer}"


def output_names(config: Mapping[str, Any], code: UserCode) -> list[str]:
    """The programmed outputs the code may switch, by name."""
    return [
        item.name or (f"O{item.fixed}" if item.fixed else f"Output {item.number}")
        for item in output_items(config)
        if code.may_switch(item.terminal, item.fixed)
    ]


def user_code_info(
    panel: SmartLivingPanel, config: Mapping[str, Any]
) -> UserCodeInfo | None:
    """The user code of the PIN; None if it matches none (or not checked yet)."""
    index, code = panel.user_code_index, panel.user_code
    if index is None or code is None:
        return None
    code_type = code.type
    return UserCodeInfo(
        name=_code_name(config, index),
        number=index + 1,
        areas=[area_label(config, area) for area in sorted(code.areas)],
        code_type=code_type.name.lower() if code_type is not None else None,
        timer=timer_name(config, code.enabling_timer)
        if code.enabling_timer is not None
        else None,
        outputs=output_names(config, code),
    )


def user_code_placeholders(
    panel: SmartLivingPanel | None, config: Mapping[str, Any]
) -> dict[str, str]:
    """The user code and its areas, for a form's description ("-" if none)."""
    info = user_code_info(panel, config) if panel is not None else None
    if info is None:
        return {"user_code": "-", "user_areas": "-"}
    return {
        "user_code": f"{info.number} - {info.name}",
        "user_areas": ", ".join(info.areas) or "-",
    }


def stored_user_areas_placeholder(config: Mapping[str, Any]) -> dict[str, str]:
    """The stored user code's areas, for the items step ("-" if not known)."""
    code = stored_user_code(config)
    if code is None:
        return {"user_areas": "-"}
    areas = [area_label(config, area) for area in sorted(code.areas)]
    return {"user_areas": ", ".join(areas) or "-"}


# ------------------------------------------------------------------ checks


def _user_code_text(panel: SmartLivingPanel, config: Mapping[str, Any]) -> str:
    index = panel.user_code_index or 0
    return f"{index + 1} - {_code_name(config, index)}"


def zone_areas(config: Mapping[str, Any], zone: int) -> tuple[int, ...] | None:
    """A zone's (1-based) areas as stored; None when not known."""
    if zone_records(config) is None:
        return None
    stored = stored_zone(config, zone)
    return stored.areas if stored is not None else None


def refusing_user_code(
    panel: SmartLivingPanel,
    config: Mapping[str, Any],
    *,
    areas: Collection[int] = (),
    zone: int | None = None,
    scenario: int | None = None,
) -> str | None:
    """The PIN's user code ("N - name") if it may not operate a target:
    any of these areas (1-based), a zone (1-based) none of whose areas is
    the code's, or a scenario (1-based) that changes areas, none of them
    the code's; None if it may.

    The live record of the code is used. Nothing is checked while the PIN
    matches no user code (the panel refuses the command then), nor what
    the stored configuration does not tell (a zone's areas, a scenario's
    modes): the panel answers for those.
    """
    code = panel.user_code
    if code is None:
        return None
    allowed = all(code.may_operate(area) for area in areas)
    if allowed and zone is not None:
        found = zone_areas(config, zone)
        allowed = not found or code.shares_area(found)
    if allowed and scenario is not None:
        modes = scenario_area_modes(config).get(scenario)
        allowed = not modes or code.may_activate(modes)
    return None if allowed else _user_code_text(panel, config)


def log_user_code_limits(
    title: str, options: Mapping[str, Any], config: Mapping[str, Any]
) -> None:
    """Log (at info) the imported items the stored user code may not operate.

    The switches and selects of such areas and the bypass switches of such
    zones refuse; such scenarios get no button. Item numbers only.
    """
    code = stored_user_code(config)
    if code is None:
        return
    areas = [
        area
        for area in selected(options, config, CONF_AREAS)
        if not code.may_operate(area)
    ]
    zones = [
        zone
        for zone in selected(options, config, CONF_ZONES)
        if (found := zone_areas(config, zone)) and not code.shares_area(found)
    ]
    scenarios = [
        number
        for number in selected(options, config, CONF_SCENARIOS)
        if not code_may_activate(config, number)
    ]
    if areas or zones or scenarios:
        _LOGGER.info(
            "%s: the user code may not operate areas %s and zones %s: their "
            "switches refuse; scenarios %s change none of its areas: no button",
            title,
            areas or "-",
            zones or "-",
            scenarios or "-",
        )
