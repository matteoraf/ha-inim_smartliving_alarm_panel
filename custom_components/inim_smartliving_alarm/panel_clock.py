"""How far the panel's clock is from Home Assistant's, from the events it logs.

The panel stamps each event with its own clock. An event told as new was
logged after the previous event read started and before the current one
ended, both on Home Assistant's clock: so Home Assistant's time minus the
event's time lies in a window as wide as the time between the two reads.
The windows of consecutive events are intersected, which narrows the
estimate; a window that does not overlap the others (the panel's clock was
set, or daylight saving time changed) starts the estimate again. Nothing
is read from the panel for this. No Home Assistant imports.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum

# An offset of at least this much for sure, on EVENTS_OFF events in a row,
# means the panel's clock is off
CLOCK_OFF = timedelta(minutes=5)
EVENTS_OFF = 2
# An event whose window lies within this much of Home Assistant's clock
# means the panel's clock is right again
CLOCK_RIGHT = timedelta(minutes=2)
# The panel stamps events to the second: an event stamped at s was logged
# between s and s + 1
_STAMP_RESOLUTION = timedelta(seconds=1)


class ClockVerdict(Enum):
    """What the events seen so far say about the panel's clock."""

    UNKNOWN = "unknown"  # not enough to tell either way
    RIGHT = "right"
    BEHIND = "behind"
    AHEAD = "ahead"


@dataclass(frozen=True, slots=True)
class OffsetWindow:
    """Home Assistant's time minus the panel's, somewhere from low to high."""

    low: timedelta
    high: timedelta

    @property
    def estimate(self) -> timedelta:
        """The middle of the window."""
        return (self.low + self.high) / 2

    @property
    def uncertainty(self) -> timedelta:
        """Half the window's width."""
        return (self.high - self.low) / 2

    def overlap(self, other: "OffsetWindow") -> "OffsetWindow | None":
        """The part both windows share; None if they do not overlap."""
        low, high = max(self.low, other.low), min(self.high, other.high)
        return OffsetWindow(low, high) if low <= high else None


def event_window(
    panel_time: datetime, read_from: datetime, read_to: datetime
) -> OffsetWindow:
    """The offset window of one event (all three times with a time zone).

    read_from is when the previous event read started, read_to when the
    read that found the event ended.
    """
    return OffsetWindow(
        read_from - panel_time - _STAMP_RESOLUTION, read_to - panel_time
    )


class ClockOffset:
    """The panel clock's offset, estimated from the events told as new.

    The offset is Home Assistant's time minus the panel's: positive when
    the panel's clock is behind.
    """

    def __init__(self) -> None:
        """Start with nothing known."""
        self.window: OffsetWindow | None = None
        self.events = 0  # events in the current estimate
        self.updated: datetime | None = None
        self.verdict = ClockVerdict.UNKNOWN
        self._off_in_a_row = 0
        self._off_side: ClockVerdict | None = None

    def add(
        self, panel_time: datetime, read_from: datetime, read_to: datetime
    ) -> ClockVerdict:
        """Take one event into the estimate; the verdict after it.

        The verdict turns BEHIND or AHEAD once the offset is at least
        CLOCK_OFF for sure on EVENTS_OFF events in a row, on the same side,
        and RIGHT once an estimate lies within CLOCK_RIGHT; otherwise it
        stays as it was.
        """
        window = event_window(panel_time, read_from, read_to)
        shared = None if self.window is None else self.window.overlap(window)
        if shared is None:
            self.window, self.events = window, 1
        else:
            self.window, self.events = shared, self.events + 1
        self.updated = read_to
        side = _side_off(self.window)
        if side is None:
            self._off_in_a_row, self._off_side = 0, None
        elif side is self._off_side:
            self._off_in_a_row += 1
        else:
            self._off_in_a_row, self._off_side = 1, side
        if side is not None and self._off_in_a_row >= EVENTS_OFF:
            self.verdict = side
        elif -CLOCK_RIGHT <= self.window.low and self.window.high <= CLOCK_RIGHT:
            self.verdict = ClockVerdict.RIGHT
        return self.verdict

    def as_dict(self) -> dict[str, object] | None:
        """The estimate for a report; None before the first event."""
        if self.window is None:
            return None
        return {
            "offset_s": round(self.window.estimate.total_seconds(), 1),
            "uncertainty_s": round(self.window.uncertainty.total_seconds(), 1),
            "events": self.events,
            "verdict": self.verdict.value,
            "updated": None if self.updated is None else self.updated.isoformat(),
        }


def _side_off(window: OffsetWindow) -> ClockVerdict | None:
    """BEHIND or AHEAD when the whole window is at least CLOCK_OFF away."""
    if window.low >= CLOCK_OFF:
        return ClockVerdict.BEHIND
    if window.high <= -CLOCK_OFF:
        return ClockVerdict.AHEAD
    return None


def offset_text(offset: timedelta) -> str:
    """An offset's size for a message, e.g. "12 min" or "1 h 03 min"."""
    minutes = round(abs(offset).total_seconds() / 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours} h {minutes:02d} min"
    return f"{minutes} min"
