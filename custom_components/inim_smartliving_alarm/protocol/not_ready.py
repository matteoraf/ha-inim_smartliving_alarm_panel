"""Which zones the panel would list as not ready, predicted from its data.

Before arming areas or activating a scenario the panel can be asked which
zones would stop it. This module works out the same list without asking,
from the zone programming, the live zone states and inclusion, and the
areas' modes now and as the target would leave them. It follows what the
panel's own list holds: some zones it lists do not stop the arming (an
open delayed viewable zone when arming in total mode, for one), and the
list does not depend on whether the panel is programmed to refuse arming
with zones not ready.

A prediction only: the panel's own list, read when a command is about to be
sent, decides.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from .commands import ArmMode
from .config import ZoneConfig, ZoneType
from .status import AreaMode, ZoneState

# Zone types that can stop arming; 24 h and automation zones only when
# programmed with "no arming if not ready", any other type never
_ARMING_TYPES = frozenset(
    (ZoneType.INSTANT, ZoneType.DELAYED, ZoneType.VIEWABLE_DELAYED, ZoneType.ROUTE)
)
_OPT_IN_TYPES = frozenset((ZoneType.H24, ZoneType.AUTOMATION))
# Types that stop instant arming only
_ENTRY_EXIT_TYPES = frozenset((ZoneType.DELAYED, ZoneType.ROUTE))
_ARMING_MODES = frozenset((ArmMode.AWAY, ArmMode.STAY, ArmMode.INSTANT))
_PARTIAL_MODES = frozenset((ArmMode.STAY, ArmMode.INSTANT))


@dataclass(frozen=True, slots=True)
class ZoneNow:
    """One zone: its programming and what is known of it now.

    exists is False for a zone number whose terminal has no such zone;
    state and included are None while not known (then the zone is not
    listed).
    """

    config: ZoneConfig
    exists: bool
    state: ZoneState | None
    included: bool | None


def predict_not_ready(
    zones: Sequence[ZoneNow | None],
    areas: Mapping[int, AreaMode],
    target: Mapping[int, ArmMode],
) -> frozenset[int]:
    """The zones (0-based) the panel would list as not ready for a target.

    zones is indexed by 0-based zone number (None: not known); areas maps
    1-based areas to their mode now; target maps 1-based areas to the mode
    asked for (areas left out, or KEEP, stay as they are). A scenario's
    target is its mode per area.
    """
    changing = {
        area: mode
        for area, mode in target.items()
        if mode != ArmMode.KEEP and _changes(areas.get(area), mode)
    }
    arming = {area: mode for area, mode in changing.items() if mode in _ARMING_MODES}
    if not arming:
        return frozenset()
    partial = any(mode in _PARTIAL_MODES for mode in arming.values())
    found = set()
    for index, zone in enumerate(zones):
        if zone is not None and _listed(zone, areas, changing, arming, partial=partial):
            found.add(index)
    return frozenset(found)


def _changes(now: AreaMode | None, mode: ArmMode) -> bool:
    """Whether a mode asked for changes an area (unknown: it does)."""
    return now is None or int(now) != int(mode)


def _listed(
    zone: ZoneNow,
    areas: Mapping[int, AreaMode],
    changing: Mapping[int, ArmMode],
    arming: Mapping[int, ArmMode],
    *,
    partial: bool,
) -> bool:
    config = zone.config
    flags = config.flags
    if not _counts(zone):
        return False
    zone_areas = config.areas
    # Not when one of its areas is disarmed by the target, nor unless the
    # target arms one of them and leaves every one of them armed
    if any(changing.get(area) == ArmMode.DISARM for area in zone_areas):
        return False
    if not any(area in arming for area in zone_areas):
        return False
    if not all(
        area in arming or ((now := areas.get(area)) is not None and now.armed)
        for area in zone_areas
    ):
        return False
    if flags["no_arming_if_not_ready"]:
        return True
    if config.zone_type in _ENTRY_EXIT_TYPES:
        if config.zone_type == ZoneType.ROUTE and flags["interior"]:
            return False
        return any(arming.get(area) == ArmMode.INSTANT for area in zone_areas)
    if flags["interior"]:
        return not partial
    return True


def _counts(zone: ZoneNow) -> bool:
    """Whether a zone can be listed at all, whatever the target."""
    config = zone.config
    flags = config.flags
    if not zone.exists or not config.areas:
        return False
    if zone.included is not True or zone.state in (None, ZoneState.STANDBY):
        return False
    if flags["test_programmed"] or flags["autobypass"]:
        return False
    if config.zone_type in _OPT_IN_TYPES:
        return flags["no_arming_if_not_ready"]
    return config.zone_type in _ARMING_TYPES
