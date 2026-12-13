"""Restricted users: the code Home Assistant asks of them.

The owner picks Home Assistant users in the options (for example the user a
wall tablet is logged in as). Those users disarm, and optionally arm, only
from the alarm cards after typing a code; what they could use without the
code (area switches, arming mode selects, scenario and Stop sirens buttons,
the alarm panel without a code) refuses for them, and so do the outputs, in
both directions. Every other caller works as before: other users, and
callers without a user (automations, bridges such as HomeKit).

The code is checked here, in Home Assistant, and is never sent to the
panel: the panel still gets the stored PIN. Only a salted hash of it is
stored (entry.data), and it is never logged.
"""

import asyncio
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
import hashlib
import hmac
import logging
import os
import time
from typing import TYPE_CHECKING, Any

from homeassistant.auth import EVENT_USER_REMOVED
from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Context, Event, HomeAssistant, callback

from . import issues
from .const import (
    CODE_MAX_LENGTH,
    CODE_MIN_LENGTH,
    CODE_REQUIRED_ARM_DISARM,
    CODE_REQUIRED_OFF,
    CONF_CODE_HASH,
    CONF_CODE_REQUIRED,
    CONF_RESTRICTED_USERS,
    DATA_WRONG_CODES,
    DEFAULT_CODE_REQUIRED,
    DOMAIN,
    EVENT_WRONG_CODE,
    WRONG_CODE_WAIT,
    WRONG_CODES_BEFORE_WAIT,
)
from .errors import (
    CodeRequiredError,
    RestrictedUserError,
    TooManyWrongCodesError,
    WrongCodeError,
)
from .notifications import async_texts
from .protocol.commands import ArmMode
from .stored_config import scenario_area_modes, scenario_outputs, stored_zone

if TYPE_CHECKING:
    from .api import PanelStatus

_LOGGER = logging.getLogger(__name__)

# PBKDF2-SHA256 rounds of a new hash; each hash keeps its own count
CODE_HASH_ITERATIONS = 600_000
CODE_FORMAT_NUMBER = "number"
CODE_FORMAT_TEXT = "text"


class Guard(StrEnum):
    """What a command does that may need the code of a restricted user."""

    DISARM = "disarm"
    ARM = "arm"
    STOP_SIRENS = "stop_sirens"
    ALARM_RESET = "alarm_reset"
    BYPASS = "bypass"  # bypassing a zone while one of its areas is armed
    OUTPUT = "output"  # switching an output (also through a scenario)


# ---------------------------------------------------------------- the code


def code_length_error(code: str) -> str | None:
    """The options form's error key for a new code; None when it fits."""
    if len(code) < CODE_MIN_LENGTH:
        return "code_too_short"
    if len(code) > CODE_MAX_LENGTH:
        return "code_too_long"
    return None


def code_format(code: str) -> str:
    """number for a code of digits only (a keypad), else text."""
    return CODE_FORMAT_NUMBER if code.isascii() and code.isdigit() else CODE_FORMAT_TEXT


def hash_code(code: str) -> dict[str, Any]:
    """A new salted hash of a code, as stored. Slow: run it in the executor."""
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", code.encode(), salt, CODE_HASH_ITERATIONS)
    return {
        "salt": salt.hex(),
        "hash": digest.hex(),
        "iterations": CODE_HASH_ITERATIONS,
        "format": code_format(code),
    }


def code_matches(stored: Mapping[str, Any] | None, code: str) -> bool:
    """Whether a code is the stored one. Slow: run it in the executor."""
    if not stored:
        return False
    try:
        salt = bytes.fromhex(stored["salt"])
        expected = bytes.fromhex(stored["hash"])
        iterations = int(stored["iterations"])
    except (KeyError, TypeError, ValueError):
        return False
    digest = hashlib.pbkdf2_hmac("sha256", code.encode(), salt, iterations)
    return hmac.compare_digest(digest, expected)


# ------------------------------------------------------------ who and what


def code_required(entry: ConfigEntry) -> str:
    """The option: off, disarm or arm_disarm."""
    return entry.options.get(CONF_CODE_REQUIRED) or DEFAULT_CODE_REQUIRED


def restricted_users(entry: ConfigEntry) -> list[str]:
    """The user IDs listed in the options."""
    return list(entry.options.get(CONF_RESTRICTED_USERS) or [])


def user_of(context: Context | None) -> str | None:
    """The user a command comes from; None for automations and bridges."""
    return None if context is None else context.user_id


def is_restricted(entry: ConfigEntry, user_id: str | None) -> bool:
    """Whether the mode is on and the user is listed; no user never is."""
    return (
        user_id is not None
        and code_required(entry) != CODE_REQUIRED_OFF
        and user_id in restricted_users(entry)
    )


def guards_for_modes(modes: Iterable[int]) -> set[Guard]:
    """What a mode per area does: disarm, arm, or both (keep: nothing)."""
    found: set[Guard] = set()
    for mode in modes:
        if mode == ArmMode.DISARM:
            found.add(Guard.DISARM)
        elif mode != ArmMode.KEEP:
            found.add(Guard.ARM)
    return found


def guards_for_scenario(config: Mapping[str, Any], number: int) -> set[Guard]:
    """What a scenario (1-based) does, from its stored record.

    A scenario that switches an output also guards the output. Without the
    stored record, it may do anything.
    """
    modes = scenario_area_modes(config).get(number)
    outputs = scenario_outputs(config)
    if not modes or number not in outputs:
        return {Guard.DISARM, Guard.ARM, Guard.OUTPUT}
    found = guards_for_modes(modes.values())
    if outputs[number] is not None:
        found.add(Guard.OUTPUT)
    return found


def zone_in_armed_area(
    config: Mapping[str, Any], status: "PanelStatus | None", number: int
) -> bool:
    """Whether one of a zone's (1-based) areas is armed, or its mode is not
    known: bypassing it then guards Guard.BYPASS."""
    zone = stored_zone(config, number)
    modes = {} if status is None else status.areas.modes
    for area in zone.areas if zone is not None else ():
        mode = modes.get(area)
        if mode is None or mode.armed:
            return True
    return False


def needed(entry: ConfigEntry, user_id: str | None, guards: Iterable[Guard]) -> bool:
    """Whether a restricted user's command needs the code (or is refused).

    Arming needs it only with "before disarming and arming"; everything
    else guarded always.
    """
    if not is_restricted(entry, user_id):
        return False
    guards = set(guards)
    if code_required(entry) != CODE_REQUIRED_ARM_DISARM:
        guards.discard(Guard.ARM)
    return bool(guards)


def viewer_code(entry: ConfigEntry, user_id: str | None) -> dict[str, Any] | None:
    """For a dashboard: None for a user who is not restricted, else the
    keypad to show and whether arming asks too (never the code or hash)."""
    if not is_restricted(entry, user_id):
        return None
    stored = entry.data.get(CONF_CODE_HASH) or {}
    return {
        "format": stored.get("format", CODE_FORMAT_TEXT),
        "arm": code_required(entry) == CODE_REQUIRED_ARM_DISARM,
    }


# ------------------------------------------------------------------ checks


def refuse_if_restricted(
    entry: ConfigEntry,
    context: Context | None,
    guards: Iterable[Guard],
    *,
    target: str,
    output: bool = False,
) -> None:
    """For what takes no code: refuse a restricted user's guarded command.

    An output is refused whatever the option; the rest as needed() says.
    output: an output entity (its own message: the cards have no outputs).
    """
    guards = set(guards)
    user_id = user_of(context)
    if not needed(entry, user_id, guards):
        return
    _LOGGER.info(
        "%s: refused for restricted user %s (%s)",
        target,
        user_id,
        ", ".join(sorted(guards)),
    )
    raise RestrictedUserError(target, output=output)


@dataclass(slots=True)
class _Tries:
    """One user's wrong codes in a row, and the end of their wait."""

    count: int = 0
    until: float = 0.0


class WrongCodes:
    """Wrong codes in a row per user, in memory (a reload clears them).

    After WRONG_CODES_BEFORE_WAIT of them the user waits WRONG_CODE_WAIT
    seconds, during which every code of theirs is refused; each wrong code
    after the wait starts another. A right code starts the count again.
    A user's codes are checked one at a time (lock()), so that codes sent
    together can't all be tried before the wait starts.
    """

    def __init__(self) -> None:
        """No wrong code yet."""
        self._users: dict[str, _Tries] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    def lock(self, user_id: str) -> asyncio.Lock:
        """Held while one of the user's codes is checked and counted."""
        return self._locks.setdefault(user_id, asyncio.Lock())

    def waiting(self, user_id: str, now: float) -> int:
        """The seconds the user still waits; 0 when not waiting."""
        tries = self._users.get(user_id)
        if tries is None or tries.until <= now:
            return 0
        return max(1, round(tries.until - now))

    def add(self, user_id: str, now: float) -> bool:
        """Count a wrong code; whether it starts a wait."""
        tries = self._users.setdefault(user_id, _Tries())
        tries.count += 1
        if tries.count < WRONG_CODES_BEFORE_WAIT:
            return False
        tries.until = now + WRONG_CODE_WAIT
        return True

    def reset(self, user_id: str) -> None:
        """A right code: the count starts again."""
        self._users.pop(user_id, None)


def _now() -> float:
    """Seconds on a clock that only goes forward (for the waits)."""
    return time.monotonic()


def _wrong_codes(hass: HomeAssistant, entry: ConfigEntry) -> WrongCodes:
    """The entry's wrong codes; dropped with the entry's data on unload."""
    data: dict[str, Any] = hass.data.setdefault(DOMAIN, {}).setdefault(
        entry.entry_id, {}
    )
    codes: WrongCodes | None = data.get(DATA_WRONG_CODES)
    if codes is None:
        codes = data[DATA_WRONG_CODES] = WrongCodes()
    return codes


async def async_check(
    hass: HomeAssistant,
    entry: ConfigEntry,
    context: Context | None,
    code: str | None,
    guards: Iterable[Guard],
    *,
    target: str,
    source: str,
) -> None:
    """Check a restricted user's code before a guarded command is sent.

    Does nothing for anyone else. Raises CodeRequiredError without a code,
    TooManyWrongCodesError while the user waits, WrongCodeError for a
    wrong code. source names where the command came from (an action, the
    alarm cards) in the log and the event.
    """
    user_id = user_of(context)
    if user_id is None or not needed(entry, user_id, guards):
        return
    if not code:
        raise CodeRequiredError(target)
    wrong = _wrong_codes(hass, entry)
    # One of the user's codes at a time: the wait is checked, the code
    # compared and the result counted before the next one is looked at
    async with wrong.lock(user_id):
        now = _now()
        if seconds := wrong.waiting(user_id, now):
            raise TooManyWrongCodesError(seconds)
        if await hass.async_add_executor_job(
            code_matches, entry.data.get(CONF_CODE_HASH), code
        ):
            wrong.reset(user_id)
            return
        waiting = wrong.add(user_id, now)
    user = await hass.auth.async_get_user(user_id)
    name = user.name if user is not None and user.name else user_id
    _LOGGER.warning(
        "%s: wrong code for %s from %s (user %s)", entry.title, target, source, name
    )
    hass.bus.async_fire(
        EVENT_WRONG_CODE,
        {
            "config_entry_id": entry.entry_id,
            "target": target,
            "source": source,
            "user_id": user_id,
            "waiting": waiting,
        },
    )
    if not waiting:
        raise WrongCodeError(target)
    texts = await async_texts(hass)
    persistent_notification.async_create(
        hass,
        texts(
            "notification_wrong_codes_message",
            title=entry.title,
            user=name,
            count=str(WRONG_CODES_BEFORE_WAIT),
            seconds=str(WRONG_CODE_WAIT),
        ),
        title=texts("notification_wrong_codes_title", title=entry.title),
        notification_id=f"{DOMAIN}_{entry.entry_id}_wrong_codes",
    )
    raise TooManyWrongCodesError(WRONG_CODE_WAIT)


# ----------------------------------------------------------- removed users


async def async_check_users(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Raise the repair issue while a listed user no longer exists (a user
    created again gets a new ID, so would lose the restriction unseen);
    clear it otherwise."""
    listed = restricted_users(entry)
    if code_required(entry) == CODE_REQUIRED_OFF or not listed:
        issues.async_report_restricted_users_removed(hass, entry, 0)
        return
    existing = {user.id for user in await hass.auth.async_get_users()}
    missing = [user_id for user_id in listed if user_id not in existing]
    issues.async_report_restricted_users_removed(hass, entry, len(missing))


@callback
def async_watch_users(hass: HomeAssistant, entry: ConfigEntry) -> Any:
    """Check again when a user is removed; returns the undo."""

    async def removed(event: Event) -> None:
        if event.data.get("user_id") in restricted_users(entry):
            await async_check_users(hass, entry)

    return hass.bus.async_listen(EVENT_USER_REMOVED, removed)
