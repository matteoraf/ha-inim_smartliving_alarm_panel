"""The panel clock's offset, from the times of the events it logs, and its
repair issue."""

from datetime import UTC, datetime, timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
import pytest

from custom_components.inim_smartliving_alarm.const import DATA_COORDINATOR, DOMAIN
from custom_components.inim_smartliving_alarm.panel_clock import (
    CLOCK_OFF,
    ClockOffset,
    ClockVerdict,
    OffsetWindow,
    event_window,
    offset_text,
)

from .conftest import add_entry
from .fake_panel import FakePanel
from .test_panel_events import log, refresh

pytestmark = pytest.mark.usefixtures("socket_enabled")

T0 = datetime(2026, 12, 4, 10, 0, 0, tzinfo=UTC)
VALID_CODE = 21  # an event the fake logs as any panel would


def window(minutes: float, width: float = 10.0) -> tuple[datetime, datetime, datetime]:
    """(panel time, read from, read to) of an event logged while the panel's
    clock was minutes behind, found by reads width seconds apart."""
    read_to = T0
    read_from = read_to - timedelta(seconds=width)
    panel_time = read_to - timedelta(seconds=width / 2) - timedelta(minutes=minutes)
    return panel_time, read_from, read_to


# --------------------------------------------------------------- estimator


def test_one_event_gives_a_window_as_wide_as_the_reads() -> None:
    """Logged between the two reads: the offset is somewhere in their span,
    plus the second the panel's stamp leaves open."""
    panel_time, read_from, read_to = window(0)
    found = event_window(panel_time, read_from, read_to)
    assert found == OffsetWindow(timedelta(seconds=-6), timedelta(seconds=5))
    assert found.estimate == timedelta(seconds=-0.5)
    assert found.uncertainty == timedelta(seconds=5.5)


def test_windows_narrow_and_start_again() -> None:
    """Overlapping windows are intersected; one that does not overlap (the
    clock was set) starts the estimate again."""
    clock = ClockOffset()
    panel_time, read_from, read_to = window(10)
    clock.add(panel_time, read_from, read_to)
    clock.add(panel_time + timedelta(seconds=3), read_from, read_to)
    assert clock.events == 2
    assert clock.window is not None
    assert clock.window.uncertainty < timedelta(seconds=5)
    clock.add(*window(0))
    assert clock.events == 1
    assert abs(clock.window.estimate) < timedelta(seconds=1)


def test_behind_after_two_events_in_a_row() -> None:
    """One event is not enough: the autumn hour can put one an hour off."""
    clock = ClockOffset()
    assert clock.add(*window(10)) is ClockVerdict.UNKNOWN
    assert clock.add(*window(10)) is ClockVerdict.BEHIND
    assert offset_text(clock.window.estimate) == "10 min"


def test_ahead() -> None:
    clock = ClockOffset()
    clock.add(*window(-63))
    assert clock.add(*window(-63)) is ClockVerdict.AHEAD
    assert offset_text(clock.window.estimate) == "1 h 03 min"


def test_one_hour_off_once_is_not_raised() -> None:
    """A single event an hour off between right ones changes nothing."""
    clock = ClockOffset()
    clock.add(*window(0))
    assert clock.add(*window(-60)) is ClockVerdict.RIGHT
    assert clock.add(*window(0)) is ClockVerdict.RIGHT


def test_behind_until_right_again() -> None:
    """Raised at 5 minutes, cleared under 2: in between it stays."""
    clock = ClockOffset()
    clock.add(*window(10))
    clock.add(*window(10))
    assert clock.add(*window(3)) is ClockVerdict.BEHIND
    assert clock.add(*window(1)) is ClockVerdict.RIGHT


def test_a_wide_window_is_not_sure() -> None:
    """Reads far apart (an outage) leave the offset open: no verdict."""
    clock = ClockOffset()
    wide = CLOCK_OFF.total_seconds() * 4
    clock.add(*window(6, width=wide))
    assert clock.add(*window(6, width=wide)) is ClockVerdict.UNKNOWN


def test_for_a_report() -> None:
    clock = ClockOffset()
    assert clock.as_dict() is None
    clock.add(*window(10))
    report = clock.as_dict()
    assert report is not None
    assert report["events"] == 1
    assert report["verdict"] == "unknown"
    assert 594 < report["offset_s"] < 606
    assert report["updated"] == T0.isoformat()


# ------------------------------------------------------- in Home Assistant


def set_panel_clock(panel: FakePanel, offset: timedelta) -> None:
    """The fake panel's clock at Home Assistant's local time plus offset."""
    local = dt_util.now().replace(tzinfo=None, microsecond=0) + offset
    panel.state.clock = int((local - datetime(2000, 1, 1)).total_seconds())


def clock_issue(hass: HomeAssistant, entry: ConfigEntry) -> ir.IssueEntry | None:
    return ir.async_get(hass).async_get_issue(DOMAIN, f"panel_clock_{entry.entry_id}")


async def test_panel_clock_behind(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel
) -> None:
    """Two events 10 minutes off: the issue tells how far behind."""
    set_panel_clock(panel, -timedelta(minutes=10))
    log(panel, VALID_CODE)
    await refresh(hass, entry)
    assert clock_issue(hass, entry) is None
    log(panel, VALID_CODE)
    await refresh(hass, entry)
    issue = clock_issue(hass, entry)
    assert issue is not None
    assert issue.translation_key == "panel_clock_behind"
    assert issue.translation_placeholders == {"title": "Test Panel", "offset": "10 min"}
    assert not issue.is_fixable
    assert issue.is_persistent
    assert issue.severity is ir.IssueSeverity.WARNING

    # The clock set right: the next event clears it
    set_panel_clock(panel, timedelta())
    log(panel, VALID_CODE)
    await refresh(hass, entry)
    assert clock_issue(hass, entry) is None


async def test_panel_clock_ahead(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel
) -> None:
    set_panel_clock(panel, timedelta(minutes=30))
    log(panel, VALID_CODE)
    log(panel, VALID_CODE)
    await refresh(hass, entry)
    issue = clock_issue(hass, entry)
    assert issue is not None
    assert issue.translation_key == "panel_clock_ahead"
    assert issue.translation_placeholders["offset"] == "30 min"


async def test_events_listed_at_start_are_not_used(
    hass: HomeAssistant, panel: FakePanel
) -> None:
    """The events read at setup were logged at unknown times."""
    set_panel_clock(panel, -timedelta(hours=5))
    log(panel, VALID_CODE)
    log(panel, VALID_CODE)
    entry = await add_entry(hass, panel)
    coordinator = hass.data[DOMAIN][entry.entry_id][DATA_COORDINATOR]
    assert coordinator.clock.window is None
    assert clock_issue(hass, entry) is None
    await hass.config_entries.async_unload(entry.entry_id)


async def test_issue_survives_a_reload_and_goes_with_the_entry(
    hass: HomeAssistant, panel: FakePanel
) -> None:
    entry = await add_entry(hass, panel)
    set_panel_clock(panel, -timedelta(minutes=20))
    log(panel, VALID_CODE)
    log(panel, VALID_CODE)
    await refresh(hass, entry)
    assert clock_issue(hass, entry) is not None
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert clock_issue(hass, entry) is not None
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert clock_issue(hass, entry) is None
