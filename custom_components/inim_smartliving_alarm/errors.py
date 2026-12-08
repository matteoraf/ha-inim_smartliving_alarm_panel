"""Errors raised when a command to the panel is not carried out.

These cases are kept apart:
- ZonesNotReadyError: the integration did not send the command, because its
  own check found zones that are not ready;
- NotInUserCodeError: the integration did not send the command, because the
  PIN's user code may not operate what it acts on;
- BypassNotPossibleError: the integration did not send the command, because
  zones it was asked to bypass first can't be bypassed;
- PanelProgrammingError: the panel is in programming mode, so the command was
  not sent, or the panel entered it while the command was sent and may have
  ignored it;
- CommandRefusedError: the panel received the command and refused it (wrong
  code, code not enabled, arming not allowed while zones are not ready, ...);
- CommandFailedError: the command could not be sent, or its result could not
  be read (connection or protocol problem).

The code errors (CodeError) are apart: Home Assistant refused a restricted
user's command before anything was sent (see ha_code).
"""

from collections.abc import Awaitable, Collection, Mapping, Sequence
import logging
from typing import Any

from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from .api import (
    NotReadyError,
    ProgrammingModeError,
    SmartLivingPanel,
    ThermostatNotSetError,
)
from .const import DOMAIN
from .protocol.commands import CommandResult
from .protocol.errors import ProtocolError, UnsupportedPanelError
from .transport.base import TransportError
from .user_code import refusing_user_code

_LOGGER = logging.getLogger(__name__)

# Panel results that have a message of their own; any other is "unknown"
REFUSAL_REASONS = frozenset(
    {
        "invalid_code",
        "open_zones",
        "code_not_enabled",
        "already_in_state",
        "slot_out_of_range",
        "slot_not_connected",
        "null_terminal",
        "cannot_be_bypassed",
        "no_areas",
        "double_zone_error",
        "output_not_enabled",
        "areas_armed",
        "refused",
    }
)

_FAILURES = (TransportError, ProtocolError, UnsupportedPanelError, ValueError)


class InimCommandError(HomeAssistantError):
    """A command was not carried out."""


class ZonesNotReadyError(InimCommandError):
    """Not sent: the integration found zones that are not ready."""

    def __init__(self, target: str, zones: Sequence[int], zone_names: Sequence[str]):
        """Name the target and the zones (1-based) that are not ready."""
        super().__init__(
            translation_domain=DOMAIN,
            translation_key="zones_not_ready",
            translation_placeholders={
                "target": target,
                "zones": ", ".join(zone_text(zone, zone_names) for zone in zones),
            },
        )
        self.zones = tuple(zones)


class BypassNotPossibleError(InimCommandError):
    """Not sent: "Arm with bypass" can't bypass zones that are not ready.

    The zones can't be bypassed (unbypassable, outside the user code's
    areas, no physical slot) or, with delayed_instant, are delayed zones that
    stop arming in instant mode.
    """

    def __init__(
        self,
        target: str,
        zones: Sequence[int],
        zone_names: Sequence[str],
        *,
        delayed_instant: bool = False,
    ) -> None:
        """Name the target and the zones (1-based)."""
        super().__init__(
            translation_domain=DOMAIN,
            translation_key="bypass_delayed_instant"
            if delayed_instant
            else "bypass_not_possible",
            translation_placeholders={
                "target": target,
                "zones": ", ".join(zone_text(zone, zone_names) for zone in zones),
            },
        )
        self.zones = tuple(zones)


class PanelProgrammingError(InimCommandError):
    """The panel is in programming mode, so the command was not carried out."""

    def __init__(self, target: str, *, sent: bool) -> None:
        """Name the target; sent says whether the command had been sent."""
        super().__init__(
            translation_domain=DOMAIN,
            translation_key="panel_programming_started"
            if sent
            else "panel_programming",
            translation_placeholders={"target": target},
        )
        self.sent = sent


class CommandRefusedError(InimCommandError):
    """The panel refused the command."""

    def __init__(self, target: str, result: CommandResult) -> None:
        """Name the target and keep the panel's result."""
        reason = result.reason if result.reason in REFUSAL_REASONS else "unknown"
        super().__init__(
            translation_domain=DOMAIN,
            translation_key=f"refused_{reason}",
            translation_placeholders={"target": target, "code": str(result.code)},
        )
        self.reason = reason
        self.code = result.code


class NotInUserCodeError(InimCommandError):
    """Not sent: the PIN's user code may not operate the target."""

    reason = "not_in_user_code"

    def __init__(self, user_code: str, target: str) -> None:
        """Name the user code and the target."""
        super().__init__(
            translation_domain=DOMAIN,
            translation_key="not_in_user_code",
            translation_placeholders={"user_code": user_code, "target": target},
        )


class CommandFailedError(InimCommandError):
    """The command could not be sent or its result could not be read."""

    def __init__(self, target: str, error: Exception) -> None:
        """Name the target and the underlying error."""
        super().__init__(
            translation_domain=DOMAIN,
            translation_key="command_failed",
            translation_placeholders={"target": target, "error": str(error)},
        )


class ThermostatSettingError(InimCommandError):
    """The panel did not keep a thermostat setting that was written."""

    def __init__(self, target: str) -> None:
        """Name the thermostat."""
        super().__init__(
            translation_domain=DOMAIN,
            translation_key="thermostat_not_set",
            translation_placeholders={"target": target},
        )


class CodeError(ServiceValidationError):
    """Not sent: a restricted user's command needs the code, or may not be
    given at all (see ha_code)."""

    def __init__(self, key: str, **placeholders: str) -> None:
        """The message's translation key and placeholders."""
        super().__init__(
            translation_domain=DOMAIN,
            translation_key=key,
            translation_placeholders=placeholders,
        )


class CodeRequiredError(CodeError):
    """Not sent: a restricted user gave no code."""

    def __init__(self, target: str) -> None:
        """Name the target."""
        super().__init__("code_required", target=target)


class WrongCodeError(CodeError):
    """Not sent: a restricted user gave a wrong code."""

    def __init__(self, target: str) -> None:
        """Name the target."""
        super().__init__("wrong_code", target=target)


class TooManyWrongCodesError(CodeError):
    """Not sent: the user gave too many wrong codes and waits."""

    def __init__(self, seconds: int) -> None:
        """The seconds left to wait."""
        super().__init__("too_many_wrong_codes", seconds=str(seconds))
        self.seconds = seconds


class RestrictedUserError(CodeError):
    """Not sent: restricted users may not do this here (outputs: at all)."""

    def __init__(self, target: str, *, output: bool = False) -> None:
        """Name the target; output: it is an output."""
        super().__init__(
            "restricted_user_output" if output else "restricted_user", target=target
        )


def check_operable(
    panel: SmartLivingPanel,
    config: Mapping[str, Any],
    target: str,
    *,
    areas: Collection[int] = (),
    zone: int | None = None,
    scenario: int | None = None,
) -> None:
    """Raise NotInUserCodeError, before anything is sent, if the PIN's user
    code may not operate a target (see user_code.refusing_user_code)."""
    user_code = refusing_user_code(
        panel, config, areas=areas, zone=zone, scenario=scenario
    )
    if user_code is None:
        return
    _LOGGER.warning("%s: not sent, not operated by user code %s", target, user_code)
    raise NotInUserCodeError(user_code, target)


def zone_text(zone: int, zone_names: Sequence[str]) -> str:
    """A zone (1-based) as its label and number, e.g. "Front door (3)"."""
    name = zone_names[zone - 1] if 0 < zone <= len(zone_names) else ""
    return f"{name} ({zone})" if name else str(zone)


async def async_send_command(
    command: Awaitable[CommandResult],
    target: str,
    *,
    zone_names: Sequence[str] = (),
) -> None:
    """Wait for a command and raise an InimCommandError unless it was carried out.

    target names what the command acts on (an area, zone or scenario label)
    in the error message; zone_names labels the zones of a not-ready error.
    """
    try:
        result = await command
    except NotReadyError as err:
        zones = sorted(zone + 1 for zone in err.zones)
        _LOGGER.warning("%s: not sent, zones not ready: %s", target, zones)
        raise ZonesNotReadyError(target, zones, zone_names) from err
    except ProgrammingModeError as err:
        _LOGGER.warning("%s: %s", target, err)
        raise PanelProgrammingError(target, sent=err.sent) from err
    except _FAILURES as err:
        _LOGGER.warning("%s: command failed: %s", target, err)
        raise CommandFailedError(target, err) from err
    if not result.ok:
        _LOGGER.warning(
            "%s: refused by the panel: %s (result %s)",
            target,
            result.reason,
            result.code,
        )
        raise CommandRefusedError(target, result)


async def async_write_thermostat[T](write: Awaitable[T], target: str) -> T:
    """Wait for a thermostat write; raise an InimCommandError if it was not
    carried out, else return its result."""
    try:
        return await write
    except ProgrammingModeError as err:
        _LOGGER.warning("%s: %s", target, err)
        raise PanelProgrammingError(target, sent=err.sent) from err
    except ThermostatNotSetError as err:
        _LOGGER.warning("%s: %s", target, err)
        raise ThermostatSettingError(target) from err
    except _FAILURES as err:
        _LOGGER.warning("%s: thermostat not changed: %s", target, err)
        raise CommandFailedError(target, err) from err
