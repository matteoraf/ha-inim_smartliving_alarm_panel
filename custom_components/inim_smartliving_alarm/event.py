"""Event entities: what the panel logs, told as it happens.

One entity per group of events (alarms, tamper, faults, arming, bypass,
access). Each event logged since the last read is told once, oldest first,
with its type and data; the events read at a start, or after the log was
cleared, are only listed by the event log sensor.
"""

from datetime import timedelta
import logging
from typing import Any, override

from homeassistant.components.event import EventEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import DATA_COORDINATOR, DOMAIN
from .coordinator import InimDataUpdateCoordinator
from .entity import InimCoordinatorEntity, OncePerData, panel_device_info
from .event_log import EventLog, group_event_types
from .notifications import ENGLISH, async_texts
from .protocol.event_types import EventGroup, event_group
from .selection import panel_config

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 0

# The base class's time of the last event (see _trigger_event)
_LAST_EVENT = "_EventEntity__last_event_triggered"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """One event entity per group of the panel's events."""
    coordinator: InimDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id][
        DATA_COORDINATOR
    ]
    async_add_entities(
        InimPanelEventEntity(coordinator, entry, group) for group in EventGroup
    )


class InimPanelEventEntity(InimCoordinatorEntity, EventEntity):
    """The panel's events of one group, as they are logged."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: InimDataUpdateCoordinator,
        entry: ConfigEntry,
        group: EventGroup,
    ) -> None:
        """An entity for one group's events."""
        super().__init__(coordinator)
        self._group = group
        self._entry = entry
        self._attr_translation_key = f"events_{group.value}"
        self._attr_unique_id = f"{entry.entry_id}_events_{group.value}"
        self._attr_event_types = group_event_types(group)
        self._attr_device_info = panel_device_info(entry)
        self._polls = OncePerData()
        self._events: EventLog | None = None

    # Final in newer Home Assistant versions, which space the events
    # themselves; kept for the older versions the integration supports
    @override  # type: ignore[misc]
    def _trigger_event(
        self, event_type: str, event_attributes: dict[str, Any] | None = None
    ) -> None:
        """Take an event, a millisecond after the last at the earliest.

        Each event must be a state change of its own: a state trigger fires
        only when the state (the event's time, to the millisecond) changes.
        Newer Home Assistant versions do this themselves; on older ones an
        event told within a millisecond of the last is moved forward here.
        """
        last = getattr(self, _LAST_EVENT, None)
        super()._trigger_event(event_type, event_attributes)
        told = getattr(self, _LAST_EVENT, None)
        if last is not None and told is not None:
            setattr(self, _LAST_EVENT, max(told, last + timedelta(milliseconds=1)))

    @property
    @override
    def available(self) -> bool:
        """Always: the entity shows the last event told, a past fact, and is
        told a new one only when the panel logs it. Going unavailable while
        the panel cannot be read, and back, would look like a new event to
        an automation."""
        return True

    @property
    @override
    def suggested_object_id(self) -> str | None:
        """events_alarms and so on: the ID does not depend on the language."""
        return f"events_{self._group.value}"

    @override
    async def async_added_to_hass(self) -> None:
        """Load the names and texts, then take the data read meanwhile.

        The data of a start carries no events to tell (they are only
        listed), so nothing old is told; a poll that came while the texts
        loaded is.
        """
        try:
            model = self.coordinator.panel.model
        except RuntimeError:
            model = None
        english = await async_texts(self.hass, ENGLISH)
        self._events = EventLog(panel_config(self._entry.data), model, english, english)
        await super().async_added_to_hass()
        self._tell_new_events()

    @callback
    @override
    def _handle_coordinator_update(self) -> None:
        """Tell this group's new events, then show the entity."""
        self._tell_new_events()
        super()._handle_coordinator_update()

    def _tell_new_events(self) -> None:
        """Tell this group's events of new data, oldest first, each on its own."""
        data = self.coordinator.data
        events = self._events
        if events is not None and self._polls.take(data) and data.events_to_fire:
            time_zone = dt_util.get_default_time_zone()
            for logged in reversed(data.events_to_fire):  # newest first
                if event_group(logged.event.code) is not self._group:
                    continue
                trigger = events.trigger(logged, time_zone)
                if trigger is None:
                    continue
                _LOGGER.debug("%s: %s", self.entity_id, trigger.event_type)
                self._trigger_event(trigger.event_type, trigger.attributes)
                self.async_write_ha_state()
