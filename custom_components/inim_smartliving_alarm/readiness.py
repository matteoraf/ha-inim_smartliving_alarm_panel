"""What happens when zones are not ready for arming.

Before arming areas or activating a scenario the integration asks the panel
which zones would prevent it. The "When zones are not ready" option decides
what then: refuse (nothing is sent, an error lists the zones) or arm anyway
with a warning. An action's `force` field arms anyway for that call. When
the installer set the panel to refuse arming with zones not ready, the
panel's own refusal always stands.

Either way an event lists the zones, for automations and announcements.

An action's `bypass_not_ready` field bypasses the zones not ready first,
then arms, in the same command session: delayed zones (delayed, delayed
viewable, route) are left as they are. Nothing is sent when a zone to bypass
can't be (unbypassable, outside the user code's areas, no physical slot) or
when a delayed zone left as it is would stop instant arming. If a bypass is
refused or the arming fails, the zones bypassed are included again. The
zones bypassed are remembered and included again when one of their areas
is disarmed (see bypass_memory).
"""

from collections.abc import Awaitable, Callable, Mapping
import logging
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .api import BypassFirst, BypassZone, NotReadyPolicy, SmartLivingPanel
from .bypass_memory import BypassMemory
from .const import (
    CONF_ZONES_NOT_READY,
    DATA_BYPASS_MEMORY,
    DATA_PANEL,
    DEFAULT_ZONES_NOT_READY,
    DOMAIN,
    EVENT_ZONES_NOT_READY,
    ZONES_NOT_READY_WARN,
)
from .errors import (
    BypassNotPossibleError,
    CommandRefusedError,
    ZonesNotReadyError,
    async_send_command,
    zone_text,
)
from .notifications import Texts, async_texts
from .protocol.commands import CommandResult
from .selection import panel_config
from .stored_config import (
    refuses_not_ready,
    stored_zone,
    zone_label,
    zone_names,
    zone_records,
)
from .user_code import refusing_user_code

_LOGGER = logging.getLogger(__name__)

ACTION_REFUSED = "refused"
ACTION_ARMED_ANYWAY = "armed_anyway"
ACTION_REFUSED_BY_PANEL = "refused_by_panel"
ACTION_ARMED_WITH_BYPASS = "armed_with_bypass"


def panel_refuses_not_ready(config: Mapping[str, Any]) -> bool | None:
    """Whether the panel itself refuses arming with zones not ready.

    Decoded from the stored general options; None when they are not stored
    (an earlier version), were read with another layout, or cannot be
    decoded.
    """
    return refuses_not_ready(config)


class ReadyCheck:
    """The decision for one command, and the zones the panel listed."""

    def __init__(
        self,
        entry: ConfigEntry,
        *,
        force: bool = False,
        bypass: "BypassPlan | None" = None,
    ) -> None:
        """Arm anyway when forced or when the option says so; bypass first
        with a bypass plan."""
        self.send_anyway = force or (
            entry.options.get(CONF_ZONES_NOT_READY, DEFAULT_ZONES_NOT_READY)
            == ZONES_NOT_READY_WARN
        )
        self.bypass = bypass
        self.zones: frozenset[int] = frozenset()  # 0-based

    def __call__(self, zones: frozenset[int]) -> bool | BypassFirst:
        """Record the zones; True sends the command anyway, a BypassFirst
        bypasses zones first."""
        self.zones = zones
        if self.bypass is not None:
            return self.bypass.decide(zones)
        return self.send_anyway


class BypassPlan:
    """Which zones "Arm with bypass" bypasses, and what became of them.

    instant_areas are the areas (1-based) the command arms in instant mode:
    a delayed zone of one of them stops the arming.
    """

    def __init__(
        self,
        panel: SmartLivingPanel,
        config: Mapping[str, Any],
        memory: BypassMemory,
        target: str,
        instant_areas: frozenset[int],
    ) -> None:
        """Nothing decided yet."""
        self._panel = panel
        self._config = config
        self._memory = memory
        self._target = target
        self._instant_areas = instant_areas
        self.left: list[int] = []  # delayed zones left as they are, 1-based
        self.bypassed: list[int] = []  # 1-based
        self.included: list[int] = []  # included again after a failure

    def decide(self, zones: frozenset[int]) -> BypassFirst:
        """The zones to bypass; raise if one can't be, before sending."""
        records = zone_records(self._config)
        names = zone_names(self._config)
        blocked: list[int] = []
        delayed_instant: list[int] = []
        bypass: list[BypassZone] = []
        for index in sorted(zones):
            number = index + 1
            record = records[index] if records and index < len(records) else None
            stored = stored_zone(self._config, number)
            if record is not None and record.delayed:
                if record.areas & self._instant_areas:
                    delayed_instant.append(number)
                else:
                    self.left.append(number)
            elif (
                (record is not None and record.unbypassable)
                or refusing_user_code(self._panel, self._config, zone=number)
                or stored is None
                or stored.slot is None
            ):
                blocked.append(number)
            else:
                bypass.append(
                    BypassZone(index, stored.slot, second_zone=stored.second_zone)
                )
        if blocked:
            _LOGGER.warning(
                "%s: not sent, zones that can't be bypassed: %s", self._target, blocked
            )
            raise BypassNotPossibleError(self._target, blocked, names)
        if delayed_instant:
            _LOGGER.warning(
                "%s: not sent, delayed zones stop instant arming: %s",
                self._target,
                delayed_instant,
            )
            raise BypassNotPossibleError(
                self._target, delayed_instant, names, delayed_instant=True
            )
        return BypassFirst(tuple(bypass), self._bypassed, self._included)

    def _bypassed(self, zone: int) -> None:
        number = zone + 1
        self.bypassed.append(number)
        stored = stored_zone(self._config, number)
        self._memory.remember(number, stored.areas if stored is not None else ())

    def _included(self, zone: int) -> None:
        self.included.append(zone + 1)
        self._memory.forget(zone + 1)

    def failed(self) -> None:
        """The command failed: zones bypassed and not included again stay
        remembered."""
        if left := [zone for zone in self.bypassed if zone not in self.included]:
            self._memory.not_included_again(left)

    def accepted(self) -> None:
        """The panel accepted the arming."""
        self._memory.arming_accepted(self.bypassed)


async def async_arm(
    hass: HomeAssistant,
    entry: ConfigEntry,
    command: Callable[[NotReadyPolicy], Awaitable[CommandResult]],
    target: str,
    *,
    force: bool = False,
    bypass_not_ready: bool = False,
    instant_areas: frozenset[int] = frozenset(),
) -> None:
    """Send an arming command with the zone check; raise unless carried out.

    command builds the API call from the policy (the ReadyCheck). Refused
    for zones not ready: the event fires and ZonesNotReadyError is raised.
    Sent anyway: the event fires and a notification lists the zones. With
    bypass_not_ready the zones are bypassed first (instant_areas: the areas
    armed in instant mode); the event and a notification list them.
    """
    config = panel_config(entry.data)
    names = zone_names(config)
    plan = None
    if bypass_not_ready:
        entry_data = hass.data[DOMAIN][entry.entry_id]
        plan = BypassPlan(
            entry_data[DATA_PANEL],
            config,
            entry_data[DATA_BYPASS_MEMORY],
            target,
            instant_areas,
        )
    check = ReadyCheck(entry, force=force, bypass=plan)
    try:
        await async_send_command(command(check), target, zone_names=names)
    except ZonesNotReadyError as err:
        _fire(hass, entry, target, err.zones, ACTION_REFUSED, config)
        raise
    except CommandRefusedError as err:
        if plan is not None:
            plan.failed()
        # Sent anyway, the panel itself refused it for the open zones
        if check.zones and err.reason == "open_zones":
            zones = sorted(zone + 1 for zone in check.zones)
            _fire(hass, entry, target, zones, ACTION_REFUSED_BY_PANEL, config)
        raise
    except Exception:
        if plan is not None:
            plan.failed()
        raise
    if plan is not None:
        if check.zones:
            await _async_armed_with_bypass(hass, entry, target, check, plan, config)
        return
    if check.zones:
        zones = sorted(zone + 1 for zone in check.zones)
        _LOGGER.warning("%s: armed with zones not ready: %s", target, zones)
        _fire(hass, entry, target, zones, ACTION_ARMED_ANYWAY, config)
        texts = await async_texts(hass)
        persistent_notification.async_create(
            hass,
            _warning(texts, target, zones, names, panel_refuses_not_ready(config)),
            title=texts("notification_armed_not_ready_title", target=target),
            notification_id=f"{entry.entry_id}_armed_not_ready",
        )


async def _async_armed_with_bypass(
    hass: HomeAssistant,
    entry: ConfigEntry,
    target: str,
    check: ReadyCheck,
    plan: BypassPlan,
    config: Mapping[str, Any],
) -> None:
    """Armed after bypassing zones: remember it, fire the event, notify."""
    plan.accepted()
    zones = sorted(zone + 1 for zone in check.zones)
    _LOGGER.info(
        "%s: armed after bypassing zones %s (delayed zones left: %s)",
        target,
        plan.bypassed,
        plan.left,
    )
    _fire(
        hass,
        entry,
        target,
        zones,
        ACTION_ARMED_WITH_BYPASS,
        config,
        bypassed=plan.bypassed,
    )
    texts = await async_texts(hass)
    names = zone_names(config)
    message = texts(
        "notification_armed_with_bypass_message",
        target=target,
        zones="\n".join(f"- {zone_text(zone, names)}" for zone in plan.bypassed) or "-",
    )
    if plan.left:
        message += "\n\n" + texts(
            "notification_armed_with_bypass_delayed",
            zones="\n".join(f"- {zone_text(zone, names)}" for zone in plan.left),
        )
    persistent_notification.async_create(
        hass,
        message,
        title=texts("notification_armed_with_bypass_title", target=target),
        notification_id=f"{entry.entry_id}_armed_with_bypass",
    )


def _fire(
    hass: HomeAssistant,
    entry: ConfigEntry,
    target: str,
    zones: list[int] | tuple[int, ...],
    action: str,
    config: Mapping[str, Any],
    *,
    bypassed: list[int] | None = None,
) -> None:
    hass.bus.async_fire(
        EVENT_ZONES_NOT_READY,
        {
            "config_entry_id": entry.entry_id,
            "target": target,
            "action": action,
            "zones": _zone_list(config, zones),
            "bypassed": _zone_list(config, bypassed or []),
            "panel_refuses_not_ready": panel_refuses_not_ready(config),
        },
    )


def _zone_list(
    config: Mapping[str, Any], zones: list[int] | tuple[int, ...]
) -> list[dict[str, Any]]:
    return [{"zone_id": zone, "zone_name": zone_label(config, zone)} for zone in zones]


def _warning(
    texts: Texts,
    target: str,
    zones: list[int],
    names: list[str],
    panel_refuses: bool | None,
) -> str:
    listed = "\n".join(f"- {zone_text(zone, names)}" for zone in zones)
    ending = (
        "notification_armed_not_ready_panel_allows"
        if panel_refuses is False
        else "notification_armed_not_ready_can_trigger"
    )
    return (
        texts("notification_armed_not_ready_message", target=target, zones=listed)
        + "\n\n"
        + texts(ending)
    )
