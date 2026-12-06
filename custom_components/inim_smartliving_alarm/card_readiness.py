"""Readiness for dashboards: predicted from the data polled, checked on demand.

The marks a dashboard shows (a scenario or an area that zones not ready would
block) are a prediction, worked out with protocol.not_ready from the stored
zone programming and the last poll: no panel reads. Before a command is
confirmed, the panel itself is asked (PanelChecks): one check at a time per
target, and an answer younger than CHECK_REUSE is given again, so dialogs
opened over and over do not flood the panel's link. The command checks
once more when it is sent.
"""

import asyncio
from collections.abc import Awaitable, Callable, Mapping
import time
from typing import Any

from .api import PanelStatus
from .const import CONF_AREAS
from .protocol.commands import ArmMode
from .protocol.not_ready import ZoneNow, predict_not_ready
from .selection import (
    is_disarm_scenario,
    operable_areas,
    scenarios_with_button,
    selected,
)
from .stored_config import scenario_area_modes, stored_zones, zone_records

# A panel's answer to a check is given again for this long (seconds)
CHECK_REUSE = 1.0
_ARM_MODE_VALUES = frozenset(mode.value for mode in ArmMode)
_ARMING = frozenset((ArmMode.AWAY, ArmMode.STAY, ArmMode.INSTANT))


def zones_now(config: Mapping[str, Any], status: PanelStatus) -> list[ZoneNow | None]:
    """Each zone's programming and live state, by 0-based zone number.

    Empty when the zone records are not stored (nothing can be predicted).
    """
    records = zone_records(config)
    if records is None:
        return []
    exists = {zone.number: zone.exists for zone in stored_zones(config)}
    states = status.zone_states
    included = status.zone_inclusion.included
    return [
        ZoneNow(
            config=record,
            exists=exists.get(index + 1, False),
            state=states[index] if index < len(states) else None,
            included=included[index] if index < len(included) else None,
        )
        for index, record in enumerate(records)
    ]


def predict(
    config: Mapping[str, Any], status: PanelStatus, target: Mapping[int, ArmMode]
) -> list[int]:
    """The zones (1-based) predicted not ready for a target (area -> mode)."""
    zones = predict_not_ready(zones_now(config, status), status.areas.modes, target)
    return sorted(zone + 1 for zone in zones)


def shared_not_ready(
    config: Mapping[str, Any],
    status: PanelStatus | None,
    target: Mapping[int, ArmMode],
) -> frozenset[int]:
    """Zones (0-based) not ready only because the target arms their areas
    together.

    The panel is asked one area at a time, so a zone of two areas armed by
    the same command is listed by neither read. For a target arming two or
    more areas, these are the zones the prediction lists that have two or
    more of their areas among the areas armed; to be added to the panel's
    reads. Empty for a single area, or without a poll or zone records.
    """
    arming = frozenset(area for area, mode in target.items() if mode in _ARMING)
    if len(arming) < 2 or status is None:
        return frozenset()
    zones = zones_now(config, status)
    predicted = predict_not_ready(zones, status.areas.modes, target)
    return frozenset(
        index
        for index in predicted
        if (zone := zones[index]) is not None and len(zone.config.areas & arming) >= 2
    )


def scenario_target(config: Mapping[str, Any], number: int) -> dict[int, ArmMode]:
    """A scenario's (1-based) mode per area, as stored."""
    return {
        area: ArmMode(mode)
        for area, mode in scenario_area_modes(config).get(number, {}).items()
        if mode in _ARM_MODE_VALUES
    }


def snapshot(
    options: Mapping[str, Any], config: Mapping[str, Any], status: PanelStatus
) -> dict[str, dict[str, list[int]]]:
    """The predictions a dashboard shows.

    Per scenario with a button, the zones that would block it (not the
    active scenario, nor one that only disarms); per imported area of the
    user code that is not armed, the zones that would block arming it in
    total mode. Keys are the 1-based numbers as text.
    """
    zones = zones_now(config, status)
    modes = status.areas.modes
    scenarios = {}
    for number in scenarios_with_button(options, config):
        if number - 1 == status.active_scenario or is_disarm_scenario(config, number):
            continue
        found = predict_not_ready(zones, modes, scenario_target(config, number))
        scenarios[str(number)] = sorted(zone + 1 for zone in found)
    areas = {}
    for number in operable_areas(config, selected(options, config, CONF_AREAS)):
        mode = modes.get(number)
        if mode is not None and mode.armed:
            continue
        found = predict_not_ready(zones, modes, {number: ArmMode.AWAY})
        areas[str(number)] = sorted(zone + 1 for zone in found)
    return {"scenarios": scenarios, "areas": areas}


class PanelChecks:
    """The panel's own answer for a target: one read at a time per target,
    an answer reused for CHECK_REUSE seconds."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        """No answers yet."""
        self._clock = clock
        self._running: dict[Any, asyncio.Future[frozenset[int]]] = {}
        self._answers: dict[Any, tuple[float, frozenset[int]]] = {}

    async def check(
        self, key: Any, read: Callable[[], Awaitable[frozenset[int]]]
    ) -> frozenset[int]:
        """The zones (0-based) not ready for the target named by key."""
        answer = self._answers.get(key)
        if answer is not None and self._clock() - answer[0] < CHECK_REUSE:
            return answer[1]
        running = self._running.get(key)
        if running is None:
            running = self._running[key] = asyncio.ensure_future(read())
            running.add_done_callback(lambda _done: self._running.pop(key, None))
        zones = await asyncio.shield(running)
        self._answers[key] = (self._clock(), zones)
        return zones
