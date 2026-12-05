"""Whether the panel's programming still matches the stored configuration.

The configuration is stored when the panel is set up, reconfigured or read
again; a change made on the panel afterwards (by the installer, or from a
keypad) is not seen by itself. The check reads the configuration with the
same reads as the Re-read panel configuration button (which look the PIN
up again, so a change to its user code is seen too), compares it with
the stored one block by block, and raises a repair issue only when they
differ: its fix reads and stores the configuration. A PIN that no longer
matches any user code asks for the current one instead. Nothing is
written to the panel.

It runs when the integration starts (unless that start has just stored
the configuration), once a week, after programming mode ends and after the
panel did not answer for a while (the panel restarts after a programming
change from the installer software). It waits a moment after the trigger,
so that the panel has settled, and is skipped if the configuration was
stored or checked a few minutes earlier.
"""

from collections.abc import Callable, Iterable
from datetime import datetime, timedelta
from enum import StrEnum
import logging
import time
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HassJob, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later, async_track_time_interval
from homeassistant.util import dt as dt_util

from . import issues
from .api import PANEL_ERRORS, ProgrammingModeError, SmartLivingPanel
from .const import DATA_INITIAL_PANEL_CONFIG, DOMAIN
from .notifications import async_texts
from .stored_config import (
    AREA_LABELS,
    AREA_RECORDS,
    CODE_LABELS,
    EXPANDER_LABELS,
    EXTRA_OUTPUT_OPTIONS,
    FIXED_OUTPUT_LABELS,
    FIXED_OUTPUT_RECORDS,
    GENERAL_OPTIONS,
    KEY_LABELS,
    KEYPAD_LABELS,
    MODEL_STRING,
    PERIPHERALS,
    PHONE_LABELS,
    PHYSICAL_MAP,
    READER_LABELS,
    SCENARIO_LABELS,
    SCENARIO_RECORDS,
    SIREN_LABELS,
    TERMINAL_RECORDS,
    TIMER_LABELS,
    USER_CODE_OUTPUTS,
    USER_CODE_RECORD,
    ZONE_LABELS,
    ZONE_RECORDS,
    changed_blocks,
    store,
)

_LOGGER = logging.getLogger(__name__)

# After a trigger, the check waits this long (the panel restarts about 40 s
# after a programming change); a new trigger meanwhile starts the wait again
CHECK_DELAY = 90.0  # seconds
# How often the check runs while the integration runs
CHECK_INTERVAL = timedelta(days=7)
# A configuration stored or checked this recently is not checked again
RECENT = 600.0  # seconds

# hass.data key: entry ID -> when its configuration was last stored or
# checked (monotonic seconds); kept across reloads of the entry
_LAST_CHECKED = f"{DOMAIN}_configuration_checked"


class CheckTrigger(StrEnum):
    """Why a check ran."""

    SETUP = "setup"
    WEEKLY = "weekly"
    PROGRAMMING_ENDED = "programming_ended"
    OUTAGE_ENDED = "outage_ended"


class CheckResult(StrEnum):
    """What a check found."""

    SAME = "same"
    CHANGED = "changed"
    FAILED = "failed"


# The word of each stored block in the issue's list of changes (a text
# change_<word> in the translations), in the order the list names them
_CHANGE_WORDS: dict[str, tuple[str, ...]] = {
    "names": (
        AREA_LABELS,
        ZONE_LABELS,
        SCENARIO_LABELS,
        KEYPAD_LABELS,
        CODE_LABELS,
        KEY_LABELS,
        READER_LABELS,
        EXPANDER_LABELS,
        TIMER_LABELS,
        SIREN_LABELS,
        PHONE_LABELS,
        FIXED_OUTPUT_LABELS,
    ),
    "zones": (ZONE_RECORDS, TERMINAL_RECORDS),
    "scenarios": (SCENARIO_RECORDS,),
    "areas": (AREA_RECORDS,),
    "outputs": (FIXED_OUTPUT_RECORDS, EXTRA_OUTPUT_OPTIONS),
    "user_code": (USER_CODE_RECORD, USER_CODE_OUTPUTS),
    "devices": (PERIPHERALS, PHYSICAL_MAP),
    "general_options": (GENERAL_OPTIONS,),
    "firmware": (MODEL_STRING,),
}


def _monotonic() -> float:
    """The clock of the "checked recently" rule (replaceable in tests)."""
    return time.monotonic()


def change_words(blocks: Iterable[str]) -> list[str]:
    """The words (keys of change_<word>) naming what changed, in order."""
    changed = set(blocks)
    return [
        word for word, names in _CHANGE_WORDS.items() if changed.intersection(names)
    ]


@callback
def async_configuration_stored(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """A configuration was just read and stored: it matches the panel."""
    hass.data.setdefault(_LAST_CHECKED, {})[entry.entry_id] = _monotonic()
    issues.async_clear(hass, entry, issues.CONFIGURATION_CHANGED)


@callback
def async_forget_entry(hass: HomeAssistant, entry_id: str) -> None:
    """Drop what is kept for an entry that is removed."""
    hass.data.get(_LAST_CHECKED, {}).pop(entry_id, None)


def _checked_recently(hass: HomeAssistant, entry_id: str) -> bool:
    when = hass.data.get(_LAST_CHECKED, {}).get(entry_id)
    return when is not None and _monotonic() - when < RECENT


class ConfigurationCheck:
    """The configuration check of one loaded entry."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        panel: SmartLivingPanel,
        *,
        reads_going_through: Callable[[], bool],
    ) -> None:
        """For an entry and its panel; reads_going_through tells whether the
        last read of the panel's status went through."""
        self._hass = hass
        self._entry = entry
        self._panel = panel
        self._reads_going_through = reads_going_through
        self._unsub_delay: CALLBACK_TYPE | None = None
        self._unsub_interval: CALLBACK_TYPE | None = None
        self._pending: CheckTrigger | None = None
        self._running = False
        self._stopped = False
        self._delay_job = HassJob(
            self._delay_over,
            f"{entry.title} configuration check",
            cancel_on_shutdown=True,
        )
        # The last check: when, why, what it found, the blocks that differ
        self.last: dict[str, Any] | None = None
        # When the waiting check and the next weekly one are due
        self._pending_at: datetime | None = None
        self._weekly_at: datetime | None = None

    def start(self, *, stored_at_setup: bool) -> None:
        """Check once a week from now on, and once now unless the setup
        has just stored the configuration.

        Nothing is checked on a schedule while the entry's "Enable polling
        for updates" system option is off.
        """
        self._stopped = False
        if self._entry.pref_disable_polling:
            return
        self._unsub_interval = async_track_time_interval(
            self._hass,
            self._weekly,
            CHECK_INTERVAL,
            name=f"{self._entry.title} weekly configuration check",
            cancel_on_shutdown=True,
        )
        self._weekly_at = dt_util.now() + CHECK_INTERVAL
        if not stored_at_setup:
            self.trigger(CheckTrigger.SETUP)

    def stop(self) -> None:
        """No more checks (the entry is unloading or Home Assistant stops)."""
        self._stopped = True
        self._pending = None
        self._pending_at = self._weekly_at = None
        for unsub in (self._unsub_delay, self._unsub_interval):
            if unsub is not None:
                unsub()
        self._unsub_delay = self._unsub_interval = None

    @callback
    def trigger(self, reason: CheckTrigger) -> None:
        """Check after CHECK_DELAY; a trigger meanwhile starts the wait again."""
        if self._stopped:
            return
        if self._unsub_delay is not None:
            self._unsub_delay()
        self._pending = reason
        self._pending_at = dt_util.now() + timedelta(seconds=CHECK_DELAY)
        self._unsub_delay = async_call_later(self._hass, CHECK_DELAY, self._delay_job)

    @callback
    def _weekly(self, _now: datetime) -> None:
        self._weekly_at = dt_util.now() + CHECK_INTERVAL
        self.trigger(CheckTrigger.WEEKLY)

    @property
    def next_check(self) -> datetime | None:
        """When the next check is due: the waiting one, else the weekly one;
        None while none is planned (polling turned off, or stopped)."""
        due = [when for when in (self._pending_at, self._weekly_at) if when]
        return min(due) if due else None

    @callback
    def _delay_over(self, _now: datetime) -> None:
        self._unsub_delay = None
        self._pending_at = None
        reason, self._pending = self._pending, None
        if reason is None or self._stopped:
            return
        if not self._reads_going_through():
            # Once the panel answers again
            self.trigger(reason)
            return
        self._entry.async_create_background_task(
            self._hass,
            self.async_check(reason),
            f"{self._entry.title} configuration check",
        )

    async def async_check(self, reason: CheckTrigger) -> CheckResult | None:
        """Read the configuration and compare it with the stored one.

        None when no check ran: one is running, or the configuration was
        stored or checked a few minutes ago.
        """
        entry_id = self._entry.entry_id
        if self._running or _checked_recently(self._hass, entry_id):
            return None
        self._running = True
        try:
            result, changed = await self._async_compare(reason)
        finally:
            self._running = False
        self.last = {
            "time": dt_util.now().isoformat(timespec="seconds"),
            "trigger": str(reason),
            "result": str(result),
            "changed": changed,
        }
        return result

    async def _async_compare(
        self, reason: CheckTrigger
    ) -> tuple[CheckResult, list[str]]:
        title = self._entry.title
        try:
            config = await self._panel.read_configuration()
        except ProgrammingModeError:
            _LOGGER.info(
                "%s: the panel configuration was not checked (%s): the panel is "
                "in programming mode; it is checked once programming has ended",
                title,
                reason,
            )
            return CheckResult.FAILED, []
        except PANEL_ERRORS as err:
            _LOGGER.info(
                "%s: the panel configuration was not checked (%s): %s; it is "
                "checked again later",
                title,
                reason,
                err,
            )
            return CheckResult.FAILED, []
        if self._stopped:
            return CheckResult.FAILED, []
        stored = self._entry.data.get(DATA_INITIAL_PANEL_CONFIG) or {}
        changed = changed_blocks(stored, store(config))
        if not self._panel.user_code_found:
            # Read empty while the PIN matches no user code: Home Assistant
            # asks for the PIN, which stores the configuration again
            changed = [
                name
                for name in changed
                if name not in (USER_CODE_OUTPUTS, USER_CODE_RECORD)
            ]
            _LOGGER.warning(
                "%s: the PIN no longer matches any user code of the panel; Home "
                "Assistant asks for the current one",
                title,
            )
            self._entry.async_start_reauth(self._hass)
        self._hass.data.setdefault(_LAST_CHECKED, {})[self._entry.entry_id] = (
            _monotonic()
        )
        if not changed:
            _LOGGER.debug(
                "%s: the panel configuration is unchanged (%s)", title, reason
            )
            issues.async_clear(self._hass, self._entry, issues.CONFIGURATION_CHANGED)
            return CheckResult.SAME, []
        _LOGGER.info(
            "%s: the panel configuration differs from the stored one (%s: %s); "
            "read it again from the repair, or with the Re-read panel "
            "configuration button or action",
            title,
            reason,
            ", ".join(changed),
        )
        texts = await async_texts(self._hass)
        words = ", ".join(texts(f"change_{word}") for word in change_words(changed))
        issues.async_report_configuration_changed(self._hass, self._entry, words)
        return CheckResult.CHANGED, changed
