"""DataUpdateCoordinator for the Inim Alarm integration.

The live status is read in polling groups, each at its own interval (see
polling.py). A full read of every group runs at setup, after commands and
on request; between them, the coordinator reads only the groups due and
tells the entities only when something changed.

In slow polling mode every group is read at one longer interval, and the
connection is closed after each read or command, so that other apps can
connect to a board that accepts one client at a time.

The reads also feed the repairs: the end of programming mode and of a long
outage start a configuration check (see config_check.py), the times of new
events estimate the panel clock's offset (see panel_clock.py), a command
refused for its PIN has the PIN looked up again, and SmartLAN/G replies
that cannot be decrypted ask for the board's user name and password.
"""

import asyncio
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
import logging
import time
from typing import cast, override

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HassJob, HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.event import async_call_later, async_track_point_in_utc_time
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from . import issues
from .api import (
    MAX_EVENTS_PER_READ,
    PANEL_ERRORS,
    LoggedEvent,
    PanelStatus,
    SmartLivingPanel,
    StatusReading,
    ThermostatReading,
    ThermostatState,
)
from .config_check import CheckTrigger, ConfigurationCheck
from .const import (
    BOARD_SMARTLAN_SI,
    CONF_BOARD,
    CONF_EVENT_LOG_SIZE,
    DEFAULT_EVENT_LOG_SIZE,
    DOMAIN,
    REAUTH_BOARD,
)
from .link_stats import FULL_READ, LinkStats
from .panel_clock import ClockOffset, ClockVerdict, offset_text
from .polling import (
    SLOW_RIDERS,
    PollGroup,
    PollSchedule,
    intervals,
    slow_intervals,
    slow_polling_minutes,
)
from .protocol.errors import DecryptionError
from .protocol.event_types import PROGRAMMING_MODE
from .protocol.thermostat import ThermostatHead
from .selection import imported_outputs, is_dimmer, panel_config
from .thermostats import TemperatureBackoff, program_time, selected_keypads
from .transport.base import ConnectError

_LOGGER = logging.getLogger(__name__)

# The groups of the status a full read reads
_STATUS_GROUPS = (
    PollGroup.ZONES,
    PollGroup.AREAS,
    PollGroup.INCLUSION,
    PollGroup.FAULTS,
)

# A refresh asked for (after a command) runs at once; another one asked for
# within this time runs once at its end
REFRESH_COOLDOWN = 1.0  # seconds
# Reads failing for longer than this (from the first failed read to the
# last) are logged when they go through again, with a hint: a panel may stop
# answering for a while after a change to its programming
LONG_OUTAGE = 20.0  # seconds
# After a command refused for its PIN, the PIN is looked up again at most
# this often
PIN_RECHECK_INTERVAL = 60.0  # seconds
# SmartLAN/G reads failing in a row because their replies cannot be
# decrypted before the board's user name and password are asked for
UNDECRYPTABLE_READS = 3


def _now() -> float:
    """The clock of the polling schedule."""
    return time.monotonic()


@dataclass(frozen=True, slots=True)
class PanelData:
    """The panel's live status, as last read."""

    status: PanelStatus  # every group's latest reading
    new_events: tuple[LoggedEvent, ...]  # read in this update, newest first
    latest_event_index: int | None  # newest event in the ring, as last known
    # Imported dimmers' levels: logical terminal (0-based) -> 0-100 or None
    output_levels: Mapping[int, int | None]
    # Of new_events, those logged since the last read, newest first: not
    # those read at a start or after the log was cleared, which are only listed
    events_to_fire: tuple[LoggedEvent, ...] = ()


class InimDataUpdateCoordinator(DataUpdateCoordinator[PanelData]):
    """Reads the Inim alarm panel's live status, group by group."""

    # Always given (Home Assistant types it as optional)
    config_entry: ConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        panel: SmartLivingPanel,
        name: str,
    ) -> None:
        """Initialize the data update coordinator."""
        self.panel = panel
        self.panel_host_port = f"{panel.transport.host}:{panel.transport.port}"
        self.intervals = intervals(entry.options)
        self.schedule = PollSchedule(self.intervals)
        self._latest_event_index: int | None = None
        # Whether the event log has been read once (its first read only lists)
        self._events_started = False
        # Whether the last event read failed (it is logged once)
        self._events_failing = False
        self._output_levels: Mapping[int, int | None] = {}
        # Keypads whose temperature read went unanswered are left out a while
        self._temperature_backoff = TemperatureBackoff(
            self.intervals.get(PollGroup.THERMOSTATS, 60.0)
        )
        # Thermostat settings written from Home Assistant and not read back
        # by a thermostat read since: keypad -> (write number, head). A read
        # of other groups that began before a write must not show the old
        # settings again.
        self._writes = 0
        self._written: dict[int, tuple[int, ThermostatHead]] = {}
        # Events read but not handed to the entities yet (a later group of
        # the same read failed), newest first
        self._pending_events: tuple[LoggedEvent, ...] = ()
        # Of those, the ones to tell as events (see PanelData.events_to_fire)
        self._pending_fire: tuple[LoggedEvent, ...] = ()
        # Whether an unexpected error was logged with its traceback (once,
        # until a read goes through)
        self._unexpected_logged = False
        # When the read whose result the data holds started, per group (the
        # polling clock): a reading that started before a command was sent
        # may not show its effect
        self.read_started: dict[PollGroup, float] = {}
        # One read at a time: a group read and a full read never overlap
        self._reading = asyncio.Lock()
        self._unsub_tick: CALLBACK_TYPE | None = None
        self._polling = False
        self._tick_job = HassJob(self._async_tick, f"{name} polling")
        # When the first of the reads failing now started, and when the last
        # one failed (None: reads go through)
        self._failing_since: float | None = None
        self._last_failure: float | None = None
        # Stopped by unload or a failed setup: slow polling mode is not
        # turned on then (_polling is also False with polling turned off)
        self._stopped = False
        # Whether this board may be held by another app
        self._board_in_use_hint = (
            entry.data.get(CONF_BOARD, BOARD_SMARTLAN_SI) == BOARD_SMARTLAN_SI
        )
        # Slow polling mode, and when it turns itself off (None: never)
        self.slow_polling = False
        self.slow_polling_until: datetime | None = None
        self._unsub_slow_polling_end: CALLBACK_TYPE | None = None
        # Repairs: the configuration check, the panel clock's offset (and
        # the issue last raised for it: behind, offset text), when the last
        # good event read started, the programming flag as last read
        self.config_check = ConfigurationCheck(
            hass,
            entry,
            panel,
            reads_going_through=lambda: self.last_update_success,
        )
        self.clock = ClockOffset()
        self._clock_issue: tuple[bool, str] | None = None
        self._event_read_from: datetime | None = None
        self._programming: bool | None = None
        # The PIN's last check: when (wall clock, for a report), why, and
        # when on the polling clock (for PIN_RECHECK_INTERVAL)
        self.pin_checked: datetime | None = None
        self.pin_check_reason: str | None = None
        self._pin_checked_at: float | None = None
        # SmartLAN/G reads failing in a row on replies that do not decrypt,
        # and whether the board's credentials were asked for since
        self._undecryptable = 0
        self._board_reauth_started = False
        # For the Diagnostics download: reads per group, unavailable periods
        self.link = LinkStats(
            self.intervals, long_period=LONG_OUTAGE, wall_clock=dt_util.now
        )

        # Home Assistant does not poll: the groups have their own schedule
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=name,
            update_interval=None,
            request_refresh_debouncer=Debouncer(
                hass, _LOGGER, cooldown=REFRESH_COOLDOWN, immediate=True
            ),
        )
        _LOGGER.info(
            "%s reads the panel every %s",
            self.name,
            ", ".join(
                f"{seconds:g} s ({group})" for group, seconds in self.intervals.items()
            ),
        )

    # ------------------------------------------------------------- full read

    @property
    def has_data(self) -> bool:
        """Whether a read has succeeded (Home Assistant types data as always
        set, but it is None until the first read)."""
        return cast(PanelData | None, self.data) is not None

    @override
    async def _async_update_data(self) -> PanelData:
        """Read every group: the status, the dimmer levels and the new events."""
        _LOGGER.debug("Polling Inim panel (%s): every group", self.name)
        async with self._reading:
            started = _now()
            try:
                try:
                    status = await self.panel.read_status()
                    if PollGroup.THERMOSTATS in self.schedule.intervals:
                        status = (await self._read_thermostats()).apply(status)
                except PANEL_ERRORS as err:
                    self._note_read_error(err)
                    self.link.read_failed(FULL_READ, err)
                    if isinstance(err, DecryptionError) and not self.has_data:
                        await self._check_board_credentials()
                    # Home Assistant logs the first failure and the recovery
                    raise self._failure(err) from err
                self._output_levels = await self._read_dimmer_levels()
                await self._read_new_events()
            except ConfigEntryAuthFailed:
                self._note_failure(started)
                raise
            except UpdateFailed:
                self._note_failure(started)
                raise
            except Exception as err:
                self._note_failure(started)
                self.link.read_failed(FULL_READ, err)
                self._log_unexpected(err)
                raise self._update_error(err) from err
            self.schedule.read_all(started)
            self.read_started.update(dict.fromkeys(_STATUS_GROUPS, started))
            self.link.read_ok(FULL_READ)
            self._note_success()
            await self._after_read(status)
            return self._panel_data(status)

    # ------------------------------------------------------- scheduled reads

    def async_start_polling(self) -> None:
        """Read the groups at their intervals, from now until stopped.

        Nothing is scheduled while the entry's "Enable polling for updates"
        system option is off; refreshes after commands still read. The end
        of slow polling mode is set again if a stop cancelled it.
        """
        self._stopped = False
        if self.slow_polling and self._unsub_slow_polling_end is None:
            self._arm_slow_polling_end(self.slow_polling_until)
        if self.config_entry.pref_disable_polling:
            _LOGGER.info("%s: polling is turned off for this entry", self.name)
            return
        self._polling = True
        self._schedule_tick()

    async def async_stop_polling(self) -> None:
        """Stop the scheduled reads, and wait for a read in progress.

        Once it returns, nothing reads the panel on a schedule: its
        connection can be closed without a read opening it again.
        """
        self._polling = False
        self._stopped = True
        if self._unsub_tick is not None:
            self._unsub_tick()
            self._unsub_tick = None
        self._cancel_slow_polling_end()
        async with self._reading:
            pass

    @property
    def _stopping(self) -> bool:
        """Whether scheduled reads must end: stopped, or Home Assistant or
        the coordinator shutting down."""
        return not self._polling or self.hass.is_stopping or self._shutdown_requested

    def polling_time(self) -> float:
        """Now, on the clock of read_started."""
        return _now()

    def _schedule_tick(self) -> None:
        if self._stopping:
            return
        if self._unsub_tick is not None:
            self._unsub_tick()
        delay = self.schedule.next_wake(_now())
        self._unsub_tick = async_call_later(self.hass, delay, self._tick_job)

    async def _async_tick(self, _fired: datetime) -> None:
        """Read the groups due, then wait for the next one."""
        self._unsub_tick = None
        try:
            async with self._reading:
                if not self._stopping and self.data is not None:
                    await self._read_due_groups()
        finally:
            self._schedule_tick()

    async def _read_due_groups(self) -> None:
        now = _now()
        due = self.schedule.due(now)
        if not due:
            return
        if self.schedule.failures == 0:
            for group in due:
                self._check_pace(group, now)
        _LOGGER.debug("Polling Inim panel (%s): %s", self.name, ", ".join(due))
        status = self.data.status
        read: list[PollGroup] = []
        try:
            for group in due:  # on an error, group is the one that failed
                if self._stopping:
                    return
                if group is not PollGroup.EVENTS:
                    status = (await self._read_group(group)).apply(status)
                    read.append(group)
                    self.link.read_ok(group)
                elif await self._read_new_events(group):
                    self.link.read_ok(group)
                # Every group of a wake-up counts from its start, so groups
                # due together stay together (one connection a read when
                # the connection is closed after each)
                self.schedule.read(group, now)
        except PANEL_ERRORS as err:
            self._note_read_error(err)
            self.link.read_failed(group, err)
            self._read_failed(status, self._failure(err), err, now)
            return
        except Exception as err:  # noqa: BLE001 - like a full read, it fails the poll
            self.link.read_failed(group, err)
            self._log_unexpected(err)
            self._read_failed(
                status,
                self._update_error(err),
                err,
                now,
            )
            return
        self._note_success()
        self.read_started.update(dict.fromkeys(read, now))
        await self._after_read(status)
        self._publish(self._panel_data(status))

    async def _read_group(self, group: PollGroup) -> StatusReading:
        """Read one group of the status (not the events)."""
        readers: dict[PollGroup, Callable[[], Awaitable[StatusReading]]] = {
            PollGroup.ZONES: self.panel.read_zones,
            PollGroup.AREAS: self.panel.read_areas,
            PollGroup.INCLUSION: self._read_inclusion,
            PollGroup.FAULTS: self.panel.read_panel_state,
            PollGroup.THERMOSTATS: self._read_thermostats,
        }
        return await readers[group]()

    async def _read_thermostats(self) -> ThermostatReading:
        """The selected keypads' thermostats.

        A keypad whose temperature read goes unanswered is left out of the
        next reads for a while (see TemperatureBackoff); the first time is
        logged, and when it answers again.
        """
        keypads = selected_keypads(
            self.config_entry.options, panel_config(self.config_entry.data)
        )
        hour, weekday = program_time(dt_util.now())
        skip = self._temperature_backoff.skipped()
        writes_before = self._writes
        reading = await self.panel.read_thermostats(
            keypads, hour=hour, weekday=weekday, skip_temperature=skip
        )
        # Writes before this read are in it
        self._written = {
            keypad: written
            for keypad, written in self._written.items()
            if written[0] > writes_before
        }
        first, again = self._temperature_backoff.record(
            (k for k in reading.thermostats if k not in skip),
            reading.temperature_failed,
        )
        for keypad in sorted(first):
            _LOGGER.warning(
                "%s: keypad %s did not answer the temperature read; it is read "
                "again later",
                self.name,
                keypad + 1,
            )
        for keypad in sorted(again):
            _LOGGER.info(
                "%s: keypad %s answers the temperature read again",
                self.name,
                keypad + 1,
            )
        return reading

    async def async_probe_thermostats(self, keypads: list[int]) -> frozenset[int]:
        """The keypads (0-based) whose thermostat can be used (see
        SmartLivingPanel.probe_thermostats), one keypad between two group
        reads: a keypad that does not answer holds the reads up for that
        keypad only."""
        found: set[int] = set()
        for keypad in keypads:
            async with self._reading:
                found |= await self.panel.probe_thermostats([keypad])
        return frozenset(found)

    @callback
    def async_thermostats_selected(self) -> None:
        """The entry's first thermostat selection was made (see
        thermostats.first_selection): read the thermostats from now on,
        starting at once."""
        options = self.config_entry.options
        self.intervals = intervals(options)
        group = PollGroup.THERMOSTATS
        if group not in self.intervals or group in self.schedule.intervals:
            return
        self._temperature_backoff = TemperatureBackoff(self.intervals[group])
        seconds = (slow_intervals(options) if self.slow_polling else self.intervals)[
            group
        ]
        self.schedule.add(group, seconds)
        self._temperature_backoff.interval = seconds
        self._schedule_tick()
        self.config_entry.async_create_background_task(
            self.hass, self.async_refresh(), f"{self.name} thermostats"
        )

    @callback
    def async_thermostat_written(self, keypad: int, head: ThermostatHead) -> None:
        """A keypad's (0-based) thermostat as read back after a write: shown
        at once. Whether it heats or cools follows with the next read: the
        panel acts on a change at its next check of that keypad."""
        self._writes += 1
        self._written[keypad] = (self._writes, head)
        if not self.has_data:
            return
        self.data = replace(
            self.data,
            status=self._with_written(self.data.status),
            new_events=(),
            events_to_fire=(),
        )
        self.async_update_listeners()

    def _with_written(self, status: PanelStatus) -> PanelStatus:
        """The status with the thermostat settings written since its
        thermostats were read."""
        if not self._written:
            return status
        thermostats = dict(status.thermostats)
        for keypad, (_, head) in self._written.items():
            old = thermostats.get(keypad)
            thermostats[keypad] = ThermostatState(
                head=head,
                weekly_setpoint=old.weekly_setpoint
                if old is not None and old.head.mode is head.mode
                else None,
                on=None if old is None else old.on,
                temperature=None if old is None else old.temperature,
            )
        return replace(status, thermostats=thermostats)

    async def _read_inclusion(self) -> StatusReading:
        """The zone inclusion, and the dimmer levels with it."""
        reading = await self.panel.read_zone_inclusion()
        self._output_levels = await self._read_dimmer_levels()
        return reading

    def _read_failed(
        self,
        status: PanelStatus,
        failure: UpdateFailed,
        err: Exception,
        started: float,
    ) -> None:
        """A group read failed: the entities become unavailable until a read
        goes through; Home Assistant logs the first failure.

        What the groups before it read is kept, without telling the
        entities: the next good read hands it over with the rest, and the
        events read meanwhile with it.
        """
        failure.__cause__ = err
        self._note_failure(started)
        self.data = replace(
            self.data,
            status=self._with_written(status),
            new_events=(),
            events_to_fire=(),
            output_levels=self._output_levels,
        )
        self.async_set_update_error(failure)

    def _log_unexpected(self, err: Exception) -> None:
        """An unexpected error: its traceback once, then at debug until a
        read goes through."""
        if self._unexpected_logged:
            _LOGGER.debug("(%s) Unexpected error fetching data: %s", self.name, err)
            return
        self._unexpected_logged = True
        _LOGGER.error(
            "(%s) Unexpected error fetching data: %s", self.name, err, exc_info=True
        )

    def _failure(self, err: Exception) -> UpdateFailed:
        """The failure of a read the panel did not answer."""
        if isinstance(err, ConnectError):
            return UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="update_cannot_connect_in_use"
                if self._board_in_use_hint
                else "update_cannot_connect",
                translation_placeholders={"address": self.panel_host_port},
            )
        return UpdateFailed(
            translation_domain=DOMAIN,
            translation_key="update_failed",
            translation_placeholders={"address": self.panel_host_port},
        )

    def _update_error(self, err: Exception) -> UpdateFailed:
        """The failure of a read that raised an unexpected error."""
        return UpdateFailed(
            translation_domain=DOMAIN,
            translation_key="update_error",
            translation_placeholders={
                "address": self.panel_host_port,
                "error": str(err),
            },
        )

    def _note_failure(self, started: float) -> None:
        """A read that started then failed: the next one waits."""
        self.schedule.failed(_now())
        if self._failing_since is None:
            self._failing_since = started
        self._last_failure = _now()

    def _note_success(self) -> None:
        """A read went through: back to the intervals.

        After a long time without answers, one line says how long, and how
        to read the panel's configuration again in case it was changed
        meanwhile (a panel may stop answering after a programming change).
        The time runs from the first failed read to the last, so one read
        that failed, followed by a long interval, is not a long time.
        """
        self.schedule.succeeded()
        self.link.read_through()
        self._unexpected_logged = False
        self._undecryptable = 0
        self._board_reauth_started = False
        if self._failing_since is None or self._last_failure is None:
            return
        seconds = self._last_failure - self._failing_since
        self._failing_since = self._last_failure = None
        if seconds >= LONG_OUTAGE:
            _LOGGER.info(
                "%s: the panel did not answer for at least %.0f s. Its "
                "configuration is checked in a moment, in case its programming "
                "was changed meanwhile; it can also be read again with the "
                "Re-read panel configuration button or action",
                self.name,
                seconds,
            )
            self.config_check.trigger(CheckTrigger.OUTAGE_ENDED)

    def _publish(self, data: PanelData) -> None:
        """Hand new data to the entities, unless nothing changed.

        Not async_set_updated_data: it would cancel a refresh waiting after
        a command.
        """
        recovered = not self.last_update_success
        if not recovered and not data.new_events and self.data is not None:
            if replace(data, new_events=(), events_to_fire=()) == replace(
                self.data, new_events=(), events_to_fire=()
            ):
                return
        self.data = data
        self.last_update_success = True
        self.last_exception = None
        if recovered:
            self.logger.info("Fetching %s data recovered", self.name)
        self.async_update_listeners()

    def _check_pace(self, group: PollGroup, now: float) -> None:
        """Report once when a group's reads keep starting late, and when
        they catch up."""
        late = self.schedule.pace(group, now)
        if late:
            _LOGGER.warning(
                "%s: the panel cannot be read every %g s (%s); reads start "
                "later than that. A longer interval in the Polling options "
                "avoids it",
                self.name,
                self.intervals[group],
                group,
            )
        elif late is False:
            _LOGGER.info(
                "%s: reads keep up with the %g s interval (%s) again",
                self.name,
                self.intervals[group],
                group,
            )

    @override
    async def async_shutdown(self) -> None:
        """Stop the configuration check too (unload, or Home Assistant
        stopping)."""
        self.config_check.stop()
        await super().async_shutdown()

    # --------------------------------------------------------------- repairs

    async def _after_read(self, status: PanelStatus) -> None:
        """What a read that went through tells the repairs."""
        if status.panel_state is not None:
            was, self._programming = self._programming, status.panel_state.programming
            if was and not self._programming:
                self.config_check.trigger(CheckTrigger.PROGRAMMING_ENDED)
        if self.panel.pin_refused:
            await self._recheck_pin()

    @callback
    def note_pin_check(self, reason: str) -> None:
        """The PIN was just looked up in the PIN table (setup or re-check)."""
        self.pin_checked = dt_util.now()
        self.pin_check_reason = reason
        self._pin_checked_at = _now()

    async def _recheck_pin(self) -> None:
        """The panel refused a command for its PIN: look the PIN up again.

        At most once every PIN_RECHECK_INTERVAL. A PIN that no longer
        matches a user code asks the user for the current one; Home
        Assistant runs one such request at a time.
        """
        if (
            self._pin_checked_at is not None
            and _now() - self._pin_checked_at < PIN_RECHECK_INTERVAL
        ):
            return
        try:
            found = await self.panel.refresh_user_code()
        except PANEL_ERRORS as err:
            _LOGGER.debug("(%s) The PIN was not looked up again: %s", self.name, err)
            self._pin_checked_at = _now()
            return
        self.note_pin_check("refused_command")
        if found:
            number = (self.panel.user_code_index or 0) + 1
            code = self.panel.user_code
            timer = code.enabling_timer if code is not None else None
            _LOGGER.warning(
                "%s: the panel refused a command for the PIN, which still "
                "matches user code %s%s",
                self.name,
                number,
                ""
                if timer is None
                else f"; user code {number} works only while timer {timer} is on",
            )
            return
        _LOGGER.warning(
            "%s: the PIN no longer matches any user code of the panel; Home "
            "Assistant asks for the current one",
            self.name,
        )
        # Looked up again only after the next refused command
        self.panel.pin_refused = False
        self.config_entry.async_start_reauth(self.hass)

    def _note_read_error(self, err: Exception) -> None:
        """Count the reads that fail on SmartLAN/G replies that cannot be
        decrypted; after UNDECRYPTABLE_READS in a row, ask for the board's
        user name and password (once, until a read goes through)."""
        if not isinstance(err, DecryptionError):
            self._undecryptable = 0
            return
        self._undecryptable += 1
        if (
            self._undecryptable < UNDECRYPTABLE_READS
            or self.data is None
            or self._board_reauth_started
        ):
            return
        self._board_reauth_started = True
        _LOGGER.warning(
            "%s: the board's replies cannot be decrypted: its user name or "
            "password may have changed; Home Assistant asks for them",
            self.name,
        )
        self.config_entry.async_start_reauth(self.hass, data={REAUTH_BOARD: True})

    async def _check_board_credentials(self) -> None:
        """At setup, a SmartLAN/G reply could not be decrypted: try once
        more, and fail setup for the credentials if it happens again."""
        try:
            await self.panel.identify()
        except DecryptionError as err:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN,
                translation_key="board_auth_failed",
                translation_placeholders={"address": self.panel_host_port},
            ) from err
        except PANEL_ERRORS:
            return

    def _new_events_read(self, events: tuple[LoggedEvent, ...]) -> None:
        """Events told as new (newest first): the end of programming mode,
        and the panel clock's offset from their times."""
        if any(
            logged.event.code == PROGRAMMING_MODE and not logged.event.activation
            for logged in events
        ):
            self.config_check.trigger(CheckTrigger.PROGRAMMING_ENDED)
        if not events or self._event_read_from is None:
            return
        read_to = dt_util.utcnow()
        time_zone = dt_util.get_default_time_zone()
        verdict = self.clock.verdict
        for logged in reversed(events):
            panel_time = logged.event.timestamp.replace(tzinfo=time_zone)
            verdict = self.clock.add(panel_time, self._event_read_from, read_to)
        self._report_clock(verdict)

    def _report_clock(self, verdict: ClockVerdict) -> None:
        """Raise, update or clear the panel clock's issue."""
        if verdict is ClockVerdict.RIGHT:
            if self._clock_issue is not None:
                _LOGGER.info("%s: the panel's clock is right again", self.name)
            self._clock_issue = None
            issues.async_clear(self.hass, self.config_entry, issues.PANEL_CLOCK)
            return
        if verdict not in (ClockVerdict.BEHIND, ClockVerdict.AHEAD):
            return
        window = self.clock.window
        if window is None:
            return
        behind = verdict is ClockVerdict.BEHIND
        text = offset_text(window.estimate)
        if self._clock_issue == (behind, text):
            return
        if self._clock_issue is None or self._clock_issue[0] != behind:
            _LOGGER.info(
                "%s: the panel's clock is about %s %s Home Assistant's, judging "
                "from the times of its events",
                self.name,
                text,
                "behind" if behind else "ahead of",
            )
        self._clock_issue = (behind, text)
        issues.async_report_panel_clock(
            self.hass, self.config_entry, behind=behind, offset=text
        )

    # ---------------------------------------------------- slow polling mode

    @property
    def _closed(self) -> bool:
        """Whether the entry is unloading or failed to set up, or Home
        Assistant is stopping: slow polling mode is not turned on then."""
        return self._stopped or self.hass.is_stopping or self._shutdown_requested

    async def async_set_slow_polling(self, on: bool) -> None:
        """Turn slow polling mode on (for the minutes set in the options) or
        off."""
        if not on:
            await self._async_end_slow_polling()
            return
        if self._closed:
            return
        minutes = slow_polling_minutes(self.config_entry.options)
        until = dt_util.utcnow() + timedelta(minutes=minutes) if minutes else None
        await self._async_start_slow_polling(until)

    async def async_restore_slow_polling(self, until: datetime | None) -> None:
        """Turn slow polling mode on again after a restart or a reload.

        until is when it was to end (None: until turned off); it is not
        turned on if that time has passed.
        """
        if self._closed or (until is not None and until <= dt_util.utcnow()):
            return
        await self._async_start_slow_polling(until)

    async def _async_start_slow_polling(self, until: datetime | None) -> None:
        """Read every group at the slow interval, closing the connection
        after each read, until the given time (None: until turned off)."""
        self._arm_slow_polling_end(until)
        if not self.slow_polling:
            self.slow_polling = True
            self.panel.set_shared(True)
            slow = slow_intervals(self.config_entry.options)
            async with self._reading:
                self.schedule = PollSchedule(slow, riders=SLOW_RIDERS)
                self._backoff_follows_schedule()
                self.schedule.read_all(_now())  # the next read is one interval away
                await self.panel.release()
            _LOGGER.info(
                "%s: slow polling mode on: the panel is read every %g s and the "
                "connection is closed after each read%s",
                self.name,
                next(iter(slow.values())),
                ""
                if until is None
                else f", until {dt_util.as_local(until).strftime('%H:%M')}",
            )
            self._schedule_tick()
        self.async_update_listeners()

    async def _async_end_slow_polling(self) -> None:
        """Back to the polling groups' intervals: every group is read now."""
        self._cancel_slow_polling_end()
        self.slow_polling_until = None
        if self.slow_polling:
            self.slow_polling = False
            self.panel.set_shared(False)
            async with self._reading:
                self.schedule = PollSchedule(self.intervals)  # every group due
                self._backoff_follows_schedule()
            _LOGGER.info(
                "%s: slow polling mode off: the panel is read at the Polling "
                "intervals again",
                self.name,
            )
            self._schedule_tick()
        self.async_update_listeners()

    def _arm_slow_polling_end(self, until: datetime | None) -> None:
        """End slow polling mode at that time (None: never)."""
        self._cancel_slow_polling_end()
        self.slow_polling_until = until
        if until is not None:
            self._unsub_slow_polling_end = async_track_point_in_utc_time(
                self.hass, self._slow_polling_ended, until
            )

    @callback
    def _slow_polling_ended(self, _fired: datetime) -> None:
        """The time set for slow polling mode is over."""
        self._unsub_slow_polling_end = None
        until = self.slow_polling_until
        self.config_entry.async_create_background_task(
            self.hass,
            self._async_end_slow_polling_at(until),
            f"{self.name} slow polling end",
        )

    async def _async_end_slow_polling_at(self, until: datetime | None) -> None:
        """End slow polling mode, unless it was turned on again meanwhile
        with another end time."""
        if self.slow_polling and self.slow_polling_until == until:
            await self._async_end_slow_polling()

    def _backoff_follows_schedule(self) -> None:
        """Cap a silent keypad's wait in time at the thermostats' interval
        now in use."""
        seconds = self.schedule.intervals.get(PollGroup.THERMOSTATS)
        if seconds is not None:
            self._temperature_backoff.interval = seconds

    def _cancel_slow_polling_end(self) -> None:
        if self._unsub_slow_polling_end is not None:
            self._unsub_slow_polling_end()
            self._unsub_slow_polling_end = None

    # --------------------------------------------------------------- parts

    def _panel_data(self, status: PanelStatus) -> PanelData:
        """The data to hand over, with the events not handed over yet."""
        new_events, self._pending_events = self._pending_events, ()
        events_to_fire, self._pending_fire = self._pending_fire, ()
        return PanelData(
            status=self._with_written(status),
            new_events=new_events,
            latest_event_index=self._latest_event_index,
            output_levels=self._output_levels,
            events_to_fire=events_to_fire,
        )

    async def _read_new_events(self, group: PollGroup | None = None) -> bool:
        """Read the events added since the last read; whether it went
        through.

        They wait, newest first, until data is handed to the entities. The
        first read after startup reads as many as the event log shows; its
        events are only listed. After a read that found the log empty, the
        events in it now are all new. An event read that fails gives none,
        and the poll goes on: the failure is logged once, and the recovery.
        A read that stops partway (a record that cannot be read) still moves
        on to the newest event, so the events not read in that window are
        not shown. A failure is counted for the Diagnostics download, under
        the events group when read as one (group given).
        """
        first = not self._events_started
        after = None if first else self._latest_event_index
        count = None
        if first:
            count = self.config_entry.options.get(
                CONF_EVENT_LOG_SIZE, DEFAULT_EVENT_LOG_SIZE
            )
            _LOGGER.info(
                "First event poll for %s, requesting up to %s recent events",
                self.name,
                count,
            )
        elif after is None:  # the log was empty at the last read
            count = MAX_EVENTS_PER_READ
        read_from = dt_util.utcnow()
        try:
            batch = await self.panel.read_events(count=count, after=after)
        except PANEL_ERRORS as err:
            if self._events_failing:
                _LOGGER.debug("Cannot read the event pointers: %s", err)
            else:
                _LOGGER.warning(
                    "Cannot read the event pointers: %s; the event log is read "
                    "again once they can be read",
                    err,
                )
                self._events_failing = True
            self.link.event_read_failed(group)
            return False
        self._events_started = True
        if self._events_failing:
            _LOGGER.info("Event pointers of %s read again", self.name)
            self._events_failing = False
        if batch.events:
            _LOGGER.info(
                "Fetched %s new compact events for %s", len(batch.events), self.name
            )
        if batch.restarted:
            _LOGGER.info(
                "The event log of %s was cleared: its events are listed, not "
                "told as new",
                self.name,
            )
            # Empty now (None): what is logged next is new
            self._latest_event_index = batch.latest_index
        elif batch.latest_index is not None:
            self._latest_event_index = batch.latest_index
        if batch.skipped:
            _LOGGER.warning(
                "%s events were logged by %s since the last read: the %s "
                "oldest are left out",
                batch.skipped + len(batch.events),
                self.name,
                batch.skipped,
            )
        if not first and not batch.restarted:
            self._pending_fire = batch.events + self._pending_fire
            self._new_events_read(batch.events)
        self._pending_events = batch.events + self._pending_events
        self._event_read_from = read_from
        return True

    async def _read_dimmer_levels(self) -> dict[int, int | None]:
        """The levels of the imported dimmers, if the panel reports them.

        Only imported dimmers are read; a failed read leaves them unknown
        until the next read.
        """
        dimmers = [
            item.terminal
            for item in imported_outputs(
                self.config_entry.options, panel_config(self.config_entry.data)
            )
            if is_dimmer(item)
            and item.terminal is not None
            and item.address is not None
        ]
        if not dimmers:
            return {}
        try:
            return await self.panel.read_output_levels(dimmers)
        except PANEL_ERRORS as err:
            _LOGGER.debug("(%s) Dimmer levels not read: %s", self.name, err)
            return {}
