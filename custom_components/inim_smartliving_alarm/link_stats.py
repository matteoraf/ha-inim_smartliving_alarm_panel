"""Figures on the reads of the panel since the entry was loaded.

For the Diagnostics download: how many reads of each polling group went
through or failed, how many event-log reads failed (they leave the
entities available), and the periods in which the entities were
unavailable, with the read that failed first and its kind of error.

Kept in memory and bounded: the figures start again when the entry is
loaded again. An error is kept as its kind only, never its message (which
names the panel's address). No Home Assistant imports.
"""

from collections import deque
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
import time
from typing import Any

from .protocol.errors import DecryptionError, ProtocolError
from .transport.base import ConnectError, ConnectionLost, ReplyTimeout

FULL_READ = "full"  # a read of every group (at the start, after a command)
PERIODS_KEPT = 10  # the last unavailable periods kept
LONG_PERIOD = 20.0  # seconds: periods at least this long are counted apart


def error_kind(err: BaseException) -> str:
    """The kind of a failed read's error, from its type only."""
    if isinstance(err, ReplyTimeout):
        return "no_reply"
    if isinstance(err, ConnectionLost):
        return "connection_lost"
    if isinstance(err, ConnectError):
        return "connect"
    if isinstance(err, DecryptionError):  # before ProtocolError: a subclass
        return "undecryptable"
    if isinstance(err, ProtocolError):  # checksum or length
        return "bad_reply"
    return "unexpected"


def _wall_clock() -> datetime:
    return datetime.now(UTC)


@dataclass(slots=True)
class _Period:
    """A time the entities were unavailable."""

    start: datetime
    started: float  # monotonic
    group: str  # whose read failed first
    error: str  # its kind
    seconds: float | None = None  # None: still going on

    def as_dict(self) -> dict[str, Any]:
        return {
            "start": self.start,
            "seconds": "ongoing" if self.seconds is None else round(self.seconds, 1),
            "group": self.group,
            "error": self.error,
        }


class LinkStats:
    """Reads that went through or failed, and the unavailable periods.

    The coordinator calls read_failed where a failed read makes the
    entities unavailable (a period starts, if none is going on), and
    read_through where a read goes through again (the period ends).
    """

    def __init__(
        self,
        groups: Iterable[str] = (),
        *,
        long_period: float = LONG_PERIOD,
        wall_clock: Callable[[], datetime] = _wall_clock,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        """Start from zero; groups are listed at zero too, and full reads."""
        self._wall_clock = wall_clock
        self._monotonic = monotonic
        self.long_period = long_period
        self.since = self._now()
        self._groups: dict[str, dict[str, int]] = {}
        for group in (*groups, FULL_READ):
            self._group(group)
        self.event_reads_failed = 0
        self._periods: deque[_Period] = deque(maxlen=PERIODS_KEPT)
        self._ongoing: _Period | None = None
        self._count = 0  # periods started, the one going on included
        self._total = 0.0  # seconds of the periods that ended
        self._longest: float | None = None
        self._long = 0
        self.last_good_read: datetime | None = None

    def _now(self) -> datetime:
        return self._wall_clock().replace(microsecond=0)

    def _group(self, group: str) -> dict[str, int]:
        return self._groups.setdefault(str(group), {"ok": 0, "failed": 0})

    @property
    def unavailable_now(self) -> bool:
        """Whether a period is going on."""
        return self._ongoing is not None

    def read_ok(self, group: str) -> None:
        """A group's read (or a full read) went through."""
        self._group(group)["ok"] += 1

    def read_failed(self, group: str, err: BaseException) -> None:
        """A group's read (or a full read) failed and the entities become
        unavailable: a period starts unless one is going on."""
        self._group(group)["failed"] += 1
        if self._ongoing is not None:
            return
        self._ongoing = _Period(
            start=self._now(),
            started=self._monotonic(),
            group=str(group),
            error=error_kind(err),
        )
        self._periods.append(self._ongoing)
        self._count += 1

    def event_read_failed(self, group: str | None = None) -> None:
        """An event-log read failed and the read went on: counted, no
        period. With the events group given, counted under it too."""
        self.event_reads_failed += 1
        if group is not None:
            self._group(group)["failed"] += 1

    def read_through(self) -> None:
        """A read went through: the period going on, if any, ends."""
        self.last_good_read = self._now()
        period, self._ongoing = self._ongoing, None
        if period is None:
            return
        period.seconds = self._monotonic() - period.started
        self._total += period.seconds
        if self._longest is None or period.seconds > self._longest:
            self._longest = period.seconds
        if period.seconds >= self.long_period:
            self._long += 1

    def as_dict(self) -> dict[str, Any]:
        """The figures for a report (times as datetimes).

        total_s, longest_s and long_count cover the periods that ended;
        count includes the one going on.
        """
        return {
            "since": self.since,
            "groups": {group: dict(counts) for group, counts in self._groups.items()},
            "event_reads_failed": self.event_reads_failed,
            "unavailable": {
                "count": self._count,
                "total_s": round(self._total, 1),
                "longest_s": None if self._longest is None else round(self._longest, 1),
                "long_count": self._long,
                "long_from_s": self.long_period,
                "last": [period.as_dict() for period in self._periods],
            },
            "last_good_read": self.last_good_read,
            "unavailable_now": self.unavailable_now,
        }
