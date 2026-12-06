"""Zones bypassed to arm, included again when one of their areas is disarmed.

"Arm with bypass" (the actions' bypass_not_ready) bypasses the zones that
are not ready before arming. Those zones are remembered, per entry, in Home
Assistant's storage, so a restart between arming and disarming keeps them.
As soon as one of a zone's areas is seen disarmed, wherever the disarm came
from (keypad, app, cloud, Home Assistant), the zone is included again; a
partial disarm includes only the zones of the disarmed areas.

- The inclusion is read again just before: a zone found included already
  (by the panel's own programming, or by the user) is only forgotten.
- A zone is never included while all its areas are armed: if an area is
  disarmed and armed again between two reads of the areas, the disarm is not
  seen, and the zone stays bypassed until the next disarm that is.
- Panel not reachable, or in programming mode: tried again on the next
  update. Refused by the panel: kept, with a repair issue naming the zones
  still bypassed, and tried again at the next disarm of one of its areas.
- A reading is used only if it started after the zone was bypassed: one
  that started earlier may not show the bypass or the arming.

The commands go out from a task of their own, one run at a time per entry;
an update during a run asks for one more run. They wait for the panel's
command session like any other command.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .api import (
    PANEL_ERRORS,
    BypassZone,
    PanelStatus,
    ProgrammingModeError,
    SmartLivingPanel,
)
from .const import DOMAIN, EVENT_ZONES_NOT_READY
from .coordinator import InimDataUpdateCoordinator
from .issues import ZONES_STILL_BYPASSED, issue_id
from .polling import PollGroup
from .protocol.status import AreaMode
from .selection import panel_config
from .stored_config import area_label, refuses_not_ready, stored_zone, zone_label

_LOGGER = logging.getLogger(__name__)

STORAGE_VERSION = 1
# Storage is written a moment after a change, and when Home Assistant stops
SAVE_DELAY = 1.0
# The event's action when zones are included again
ACTION_REINCLUDED = "reincluded"


def storage_key(entry_id: str) -> str:
    """The entry's storage key."""
    return f"{DOMAIN}.{entry_id}.bypassed"


async def async_remove_storage(hass: HomeAssistant, entry_id: str) -> None:
    """Delete an entry's remembered zones (the entry is being removed)."""
    await Store[dict[str, Any]](
        hass, STORAGE_VERSION, storage_key(entry_id)
    ).async_remove()


@dataclass(slots=True)
class Remembered:
    """A zone bypassed to arm, to include again on disarm."""

    zone: int  # 1-based
    areas: tuple[int, ...]  # 1-based, as programmed when bypassed
    bypassed_at: str  # ISO time
    # On the coordinator's clock: readings that started before are not used
    since: float
    armed_seen: bool = False  # one of its areas armed since the bypass
    refused: bool = False  # the panel refused to include it again
    # The disarmed areas when it was last refused: tried again only once
    # one of its areas is disarmed anew
    tried: frozenset[int] = field(default_factory=frozenset)

    def as_stored(self) -> dict[str, Any]:
        """What is written to storage."""
        return {
            "zone": self.zone,
            "areas": list(self.areas),
            "bypassed_at": self.bypassed_at,
            "armed_seen": self.armed_seen,
            "refused": self.refused,
        }


class BypassMemory:
    """One entry's remembered zones and the automatic re-include."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        coordinator: InimDataUpdateCoordinator,
        panel: SmartLivingPanel,
    ) -> None:
        """Nothing is remembered until async_load."""
        self._hass = hass
        self._entry = entry
        self._coordinator = coordinator
        self._panel = panel
        self._store = Store[dict[str, Any]](
            hass, STORAGE_VERSION, storage_key(entry.entry_id)
        )
        self._zones: dict[int, Remembered] = {}
        self._running = False
        self._again = False
        self._unsub: CALLBACK_TYPE | None = None
        self._listeners: list[Callable[[], None]] = []

    # ------------------------------------------------------------- lifecycle

    async def async_load(self) -> None:
        """Read the remembered zones from storage."""
        stored = await self._store.async_load() or {}
        now = self._coordinator.polling_time()
        for item in stored.get("zones", []):
            try:
                record = Remembered(
                    zone=int(item["zone"]),
                    areas=tuple(int(area) for area in item["areas"]),
                    bypassed_at=str(item.get("bypassed_at", "")),
                    since=now,
                    armed_seen=bool(item.get("armed_seen")),
                    refused=bool(item.get("refused")),
                )
            except (KeyError, TypeError, ValueError):
                continue
            self._zones[record.zone] = record
        if self._zones:
            _LOGGER.info(
                "%s: zones bypassed to arm, to include again on disarm: %s",
                self._entry.title,
                ", ".join(str(zone) for zone in sorted(self._zones)),
            )
        self._update_issue()

    @callback
    def async_start(self) -> None:
        """Follow the coordinator's updates."""
        self._unsub = self._coordinator.async_add_listener(self._updated)

    @callback
    def async_stop(self) -> None:
        """Stop following the updates (the entry is unloaded)."""
        if self._unsub is not None:
            self._unsub()
            self._unsub = None

    # ----------------------------------------------------- what is remembered

    @property
    def zones(self) -> list[Remembered]:
        """The remembered zones, by number."""
        return [self._zones[zone] for zone in sorted(self._zones)]

    @callback
    def async_add_listener(self, listener: Callable[[], None]) -> CALLBACK_TYPE:
        """Call listener when the remembered zones change."""
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    @callback
    def remember(self, zone: int, areas: Iterable[int]) -> None:
        """A zone (1-based) was bypassed to arm."""
        self._zones[zone] = Remembered(
            zone=zone,
            areas=tuple(sorted(areas)),
            bypassed_at=dt_util.utcnow().isoformat(timespec="seconds"),
            since=self._coordinator.polling_time(),
        )
        self._changed()

    @callback
    def arming_accepted(self, zones: Iterable[int]) -> None:
        """The panel accepted the arming the zones (1-based) were bypassed for.

        Only readings that start from now on are used for them.
        """
        now = self._coordinator.polling_time()
        for zone in zones:
            if (record := self._zones.get(zone)) is not None:
                record.armed_seen = True
                record.since = now
        self._changed()

    @callback
    def forget(self, zone: int) -> None:
        """A zone (1-based) was included again."""
        if self._zones.pop(zone, None) is not None:
            self._changed()

    @callback
    def not_included_again(self, zones: Iterable[int]) -> None:
        """The arming failed and these zones (1-based) could not be included
        again: they stay remembered (the next disarm, or the user, includes
        them) and are listed in the repair issue."""
        for zone in zones:
            if (record := self._zones.get(zone)) is not None:
                record.armed_seen = False
                record.refused = True
        self._changed()

    # --------------------------------------------------------------- updates

    @callback
    def _updated(self) -> None:
        """A coordinator update: note what it shows, include zones if due."""
        if self._check():
            self._start_run()

    def _status(self) -> PanelStatus | None:
        """The status, when the last read went through and the panel is not
        in programming mode."""
        data = self._coordinator.data
        if data is None or not self._coordinator.last_update_success:
            return None
        state = data.status.panel_state
        if state is not None and state.programming:
            return None
        return data.status

    def _check(self) -> list[Remembered]:
        """Note what the latest readings show; the zones to include now."""
        status = self._status()
        if status is None or not self._zones:
            return []
        areas_started = self._coordinator.read_started.get(PollGroup.AREAS)
        inclusion_started = self._coordinator.read_started.get(PollGroup.INCLUSION)
        included = status.zone_inclusion.included
        changed = False
        due = []
        for record in list(self._zones.values()):
            if (
                inclusion_started is not None
                and inclusion_started >= record.since
                and 0 < record.zone <= len(included)
                and included[record.zone - 1]
            ):
                # Included meanwhile: by the panel's programming, or the user
                del self._zones[record.zone]
                changed = True
                continue
            if areas_started is None or areas_started < record.since:
                continue
            modes = [status.areas.modes.get(area) for area in record.areas]
            if not record.armed_seen and any(
                mode is not None and mode.armed for mode in modes
            ):
                record.armed_seen = changed = True
            disarmed = frozenset(
                area
                for area, mode in zip(record.areas, modes, strict=True)
                if mode == AreaMode.DISARMED
            )
            if not disarmed:
                record.tried = frozenset()  # a later disarm tries again
            elif record.armed_seen and not (
                record.refused and disarmed <= record.tried
            ):
                due.append(record)
        if changed:
            self._changed()
        return due

    @callback
    def _start_run(self) -> None:
        """Include the due zones from a task; one run at a time."""
        if self._running:
            self._again = True
            return
        self._running = True
        self._entry.async_create_background_task(
            self._hass, self._run(), f"{self._entry.title} include bypassed zones"
        )

    async def _run(self) -> None:
        try:
            while True:
                self._again = False
                if due := self._check():
                    await self._include(due)
                if not self._again:
                    return
        finally:
            self._running = False

    async def _include(self, due: list[Remembered]) -> None:
        """Include zones again; failures are kept for a later try."""
        config = panel_config(self._entry.data)
        items = []
        no_slot = []
        for record in due:
            stored = stored_zone(config, record.zone)
            if stored is None or stored.slot is None:
                no_slot.append(record)
                continue
            items.append(
                BypassZone(record.zone - 1, stored.slot, second_zone=stored.second_zone)
            )
        if no_slot:
            self._refused(no_slot)
            self._changed()
        if not items:
            return
        try:
            result = await self._panel.reinclude_zones(items)
        except (*PANEL_ERRORS, ProgrammingModeError) as err:
            _LOGGER.debug(
                "%s: bypassed zones not included again yet: %s", self._entry.title, err
            )
            return
        by_zone = {record.zone: record for record in due}
        for zone in result.already_included | result.included:
            self._zones.pop(zone + 1, None)
        refused = [by_zone[zone + 1] for zone in result.refused if zone + 1 in by_zone]
        self._refused(refused)
        if result.included:
            numbers = sorted(zone + 1 for zone in result.included)
            areas = sorted(
                {
                    area
                    for zone in numbers
                    for area in by_zone[zone].areas
                    if self._disarmed(area)
                }
            )
            _LOGGER.info(
                "%s: included zones %s again: areas %s disarmed",
                self._entry.title,
                ", ".join(str(zone) for zone in numbers),
                ", ".join(str(area) for area in areas),
            )
            self._fire(numbers, areas)
        if refused:
            _LOGGER.warning(
                "%s: the panel refused to include zones %s again",
                self._entry.title,
                ", ".join(str(record.zone) for record in refused),
            )
        self._changed()
        if result.included:
            await self._coordinator.async_request_refresh()

    def _disarmed(self, area: int) -> bool:
        data = self._coordinator.data
        return (
            data is not None and data.status.areas.modes.get(area) == AreaMode.DISARMED
        )

    def _refused(self, records: list[Remembered]) -> None:
        for record in records:
            record.refused = True
            record.tried = frozenset(
                area for area in record.areas if self._disarmed(area)
            )

    def _fire(self, zones: list[int], areas: list[int]) -> None:
        config = panel_config(self._entry.data)
        self._hass.bus.async_fire(
            EVENT_ZONES_NOT_READY,
            {
                "config_entry_id": self._entry.entry_id,
                "target": ", ".join(area_label(config, area) for area in areas),
                "action": ACTION_REINCLUDED,
                "zones": [
                    {"zone_id": zone, "zone_name": zone_label(config, zone)}
                    for zone in zones
                ],
                "bypassed": [],
                "panel_refuses_not_ready": refuses_not_ready(config),
            },
        )

    # --------------------------------------------------------------- changes

    def _changed(self) -> None:
        """Save (a moment later), update the repair issue, tell the listeners."""
        self._store.async_delay_save(self._stored, SAVE_DELAY)
        self._update_issue()
        for listener in list(self._listeners):
            listener()

    def _stored(self) -> dict[str, Any]:
        return {"zones": [record.as_stored() for record in self.zones]}

    def _update_issue(self) -> None:
        """Raise or clear the issue for zones the panel refused to include."""
        refused = [record.zone for record in self.zones if record.refused]
        key = issue_id(ZONES_STILL_BYPASSED, self._entry.entry_id)
        if not refused:
            ir.async_delete_issue(self._hass, DOMAIN, key)
            return
        config = panel_config(self._entry.data)
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            key,
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ZONES_STILL_BYPASSED,
            translation_placeholders={
                "title": self._entry.title,
                "zones": ", ".join(zone_label(config, zone) for zone in refused),
            },
        )
