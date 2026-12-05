"""Reads per polling group and unavailable periods, for the Diagnostics
download: the counts on their own, then as the coordinator feeds them."""

from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
import pytest

from custom_components.inim_smartliving_alarm.api import SmartLivingPanel
from custom_components.inim_smartliving_alarm.link_stats import (
    FULL_READ,
    LONG_PERIOD,
    PERIODS_KEPT,
    LinkStats,
    error_kind,
)
from custom_components.inim_smartliving_alarm.polling import PollGroup
from custom_components.inim_smartliving_alarm.protocol.errors import (
    ChecksumError,
    DecryptionError,
    ProtocolError,
)
from custom_components.inim_smartliving_alarm.transport.base import (
    ConnectError,
    ConnectionLost,
    ReplyTimeout,
    TransportError,
)

from .conftest import add_entry
from .fake_panel import FakePanel
from .test_config_flow import unload_all
from .test_init_baseline import ALARM_PANEL, entity_id_for, refresh, state_of
from .test_polling import (  # noqa: F401  (a fixture)
    FakeTime,
    advance,
    clock,
    coordinator_of,
)

pytestmark = pytest.mark.usefixtures("socket_enabled")


class Clocks:
    """A wall clock and a monotonic clock, moved together by hand."""

    def __init__(self) -> None:
        self.wall = datetime(2026, 12, 5, 6, 0, 0, tzinfo=UTC)
        self.monotonic = 500.0

    def advance(self, seconds: float) -> None:
        self.wall += timedelta(seconds=seconds)
        self.monotonic += seconds


def link_stats(clocks: Clocks, groups=("zones", "areas")) -> LinkStats:
    return LinkStats(
        groups, wall_clock=lambda: clocks.wall, monotonic=lambda: clocks.monotonic
    )


# ------------------------------------------------------------ on their own


def test_starts_at_zero() -> None:
    """Every group given and full reads are listed at zero; no period."""
    clocks = Clocks()
    figures = link_stats(clocks).as_dict()
    assert figures == {
        "since": clocks.wall,
        "groups": {
            "zones": {"ok": 0, "failed": 0},
            "areas": {"ok": 0, "failed": 0},
            FULL_READ: {"ok": 0, "failed": 0},
        },
        "event_reads_failed": 0,
        "unavailable": {
            "count": 0,
            "total_s": 0.0,
            "longest_s": None,
            "long_count": 0,
            "long_from_s": LONG_PERIOD,
            "last": [],
        },
        "last_good_read": None,
        "unavailable_now": False,
    }


def test_counts_per_group() -> None:
    """Reads that went through and failed, per group; a group not given at
    the start is added when first read."""
    stats = link_stats(Clocks())
    for _ in range(3):
        stats.read_ok("zones")
    stats.read_ok(FULL_READ)
    stats.read_failed("areas", ReplyTimeout())
    stats.read_failed("areas", ReplyTimeout())
    stats.read_ok("thermostats")
    assert stats.as_dict()["groups"] == {
        "zones": {"ok": 3, "failed": 0},
        "areas": {"ok": 0, "failed": 2},
        FULL_READ: {"ok": 1, "failed": 0},
        "thermostats": {"ok": 1, "failed": 0},
    }


def test_a_period_starts_goes_on_and_ends() -> None:
    """The first failed read starts a period, with its group and error
    kind; later failures do not start another; a read that goes through
    ends it."""
    clocks = Clocks()
    stats = link_stats(clocks)
    stats.read_ok("zones")
    stats.read_through()
    clocks.advance(5)
    stats.read_failed("zones", ReplyTimeout())
    start = clocks.wall
    clocks.advance(1)
    stats.read_failed("areas", ConnectError())
    figures = stats.as_dict()
    assert figures["unavailable_now"] is True
    assert figures["unavailable"]["count"] == 1
    assert figures["unavailable"]["last"] == [
        {"start": start, "seconds": "ongoing", "group": "zones", "error": "no_reply"}
    ]
    assert figures["unavailable"]["total_s"] == 0.0  # only periods that ended
    clocks.advance(2.25)
    stats.read_through()
    figures = stats.as_dict()
    assert figures["unavailable_now"] is False
    assert figures["last_good_read"] == clocks.wall.replace(microsecond=0)
    assert figures["unavailable"]["last"][0]["seconds"] == 3.2
    assert figures["unavailable"]["total_s"] == 3.2
    assert figures["unavailable"]["longest_s"] == 3.2
    assert figures["unavailable"]["long_count"] == 0


def test_long_periods_and_totals() -> None:
    """Periods of LONG_PERIOD or more are counted apart; the total and the
    longest cover every period that ended."""
    clocks = Clocks()
    stats = link_stats(clocks)
    for seconds in (4.0, LONG_PERIOD, 31.5):
        stats.read_failed("zones", ConnectionLost())
        clocks.advance(seconds)
        stats.read_through()
    unavailable = stats.as_dict()["unavailable"]
    assert unavailable["count"] == 3
    assert unavailable["long_count"] == 2
    assert unavailable["longest_s"] == 31.5
    assert unavailable["total_s"] == 55.5


def test_only_the_last_periods_are_kept() -> None:
    """The last PERIODS_KEPT periods are listed, oldest first; the count
    and the total cover them all."""
    clocks = Clocks()
    stats = link_stats(clocks)
    for number in range(PERIODS_KEPT + 3):
        stats.read_failed("zones", ReplyTimeout())
        clocks.advance(number + 1)
        stats.read_through()
    unavailable = stats.as_dict()["unavailable"]
    assert unavailable["count"] == PERIODS_KEPT + 3
    assert [p["seconds"] for p in unavailable["last"]] == [
        float(n) for n in range(4, PERIODS_KEPT + 4)
    ]
    assert unavailable["total_s"] == sum(range(1, PERIODS_KEPT + 4))


def test_event_reads_failed_make_no_period() -> None:
    """An event-log read that failed is counted, under the events group
    when read as one, and starts no period."""
    stats = link_stats(Clocks(), groups=("events",))
    stats.event_read_failed()
    stats.event_read_failed("events")
    figures = stats.as_dict()
    assert figures["event_reads_failed"] == 2
    assert figures["groups"]["events"] == {"ok": 0, "failed": 1}
    assert figures["unavailable"]["count"] == 0
    assert figures["unavailable_now"] is False


@pytest.mark.parametrize(
    ("error", "kind"),
    [
        (ReplyTimeout("no reply from 192.0.2.1:5004"), "no_reply"),
        (ConnectionLost("connection to 192.0.2.1:5004 lost"), "connection_lost"),
        (ConnectError("cannot connect to 192.0.2.1:5004"), "connect"),
        (ChecksumError("checksum"), "bad_reply"),
        (ProtocolError("length"), "bad_reply"),
        (DecryptionError("key"), "undecryptable"),
        (TransportError("other"), "unexpected"),
        (ValueError("bad value"), "unexpected"),
        (RuntimeError("boom"), "unexpected"),
    ],
)
def test_error_kinds(error: Exception, kind: str) -> None:
    """The kind comes from the error's type; its message is never kept."""
    assert error_kind(error) == kind
    stats = link_stats(Clocks())
    stats.read_failed("zones", error)
    assert stats.as_dict()["unavailable"]["last"][0]["error"] == kind
    assert "192.0.2.1" not in repr(stats.as_dict())


# ----------------------------------------------------- fed by the coordinator


def figures_of(hass: HomeAssistant, entry: ConfigEntry) -> dict:
    return coordinator_of(hass, entry).link.as_dict()


async def test_groups_listed_from_the_start(
    hass: HomeAssistant, entry: ConfigEntry
) -> None:
    """Every polling group in use is listed, and full reads; the setup's
    full read went through."""
    figures = figures_of(hass, entry)
    assert set(figures["groups"]) == {
        PollGroup.ZONES,
        PollGroup.AREAS,
        PollGroup.INCLUSION,
        PollGroup.EVENTS,
        PollGroup.FAULTS,
        FULL_READ,
    }
    assert figures["groups"][FULL_READ] == {"ok": 1, "failed": 0}
    assert figures["last_good_read"] is not None
    assert figures["unavailable"]["count"] == 0


async def test_closed_connections_are_lost_connections(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel
) -> None:
    """A board that accepts each connection and closes it at once: the
    period's kind is connection_lost."""
    panel.refuse_connections = True
    panel.drop_client()
    await refresh(hass, entry)
    [period] = figures_of(hass, entry)["unavailable"]["last"]
    assert (period["group"], period["error"]) == (FULL_READ, "connection_lost")
    panel.refuse_connections = False
    await refresh(hass, entry)
    assert figures_of(hass, entry)["unavailable_now"] is False


async def test_one_lost_reply_makes_no_period(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel
) -> None:
    """A dropped reply repeated: the read goes through, no period."""
    coordinator = coordinator_of(hass, entry)
    transport = coordinator.panel.transport
    transport.read_reply_timeout = 0.2
    panel.drop_replies = 1
    await refresh(hass, entry)
    figures = figures_of(hass, entry)
    assert figures["groups"][FULL_READ] == {"ok": 2, "failed": 0}
    assert figures["unavailable"]["count"] == 0
    assert transport.stats.counters["reads_repeated_after_timeout"] == 1
    assert transport.stats.counters["repeated_reads_failed"] == 0


@pytest.mark.scheduled_polling
async def test_two_lost_replies_make_one_period(
    hass: HomeAssistant,
    panel: FakePanel,
    clock: FakeTime,  # noqa: F811
) -> None:
    """A group read whose repeat is left without a reply too: one period,
    with that group and no_reply, ended by the next read that goes
    through."""
    entry = await add_entry(hass, panel)
    coordinator = coordinator_of(hass, entry)
    coordinator.panel.transport.read_reply_timeout = 0.2
    await advance(hass, clock, 1)  # zones
    assert figures_of(hass, entry)["groups"][PollGroup.ZONES]["ok"] == 1
    panel.drop_replies = 2
    await advance(hass, clock, 1)  # zones fail
    assert state_of(hass, entry, ALARM_PANEL) == STATE_UNAVAILABLE
    figures = figures_of(hass, entry)
    assert figures["groups"][PollGroup.ZONES] == {"ok": 1, "failed": 1}
    assert figures["unavailable_now"] is True
    [period] = figures["unavailable"]["last"]
    assert period["group"] == PollGroup.ZONES
    assert period["error"] == "no_reply"
    assert period["seconds"] == "ongoing"
    assert coordinator.panel.transport.stats.counters["repeated_reads_failed"] == 1

    await advance(hass, clock, 1)  # read again
    assert state_of(hass, entry, ALARM_PANEL) != STATE_UNAVAILABLE
    figures = figures_of(hass, entry)
    assert figures["unavailable_now"] is False
    assert figures["unavailable"]["count"] == 1
    assert isinstance(figures["unavailable"]["last"][0]["seconds"], float)
    assert figures["last_good_read"] >= period["start"]
    await unload_all(hass)


async def test_refused_connection(
    hass: HomeAssistant, entry: ConfigEntry, refused_port: int
) -> None:
    """Full reads that cannot connect: one period, kind connect."""
    transport = coordinator_of(hass, entry).panel.transport
    port = transport.port
    await transport.close()
    transport.port = refused_port
    for _ in range(3):
        await refresh(hass, entry)
    figures = figures_of(hass, entry)
    assert figures["groups"][FULL_READ] == {"ok": 1, "failed": 3}
    assert figures["unavailable"]["count"] == 1
    [period] = figures["unavailable"]["last"]
    assert (period["group"], period["error"]) == (FULL_READ, "connect")

    transport.port = port
    await refresh(hass, entry)
    figures = figures_of(hass, entry)
    assert figures["unavailable_now"] is False
    assert figures["groups"][FULL_READ] == {"ok": 2, "failed": 3}


@pytest.mark.scheduled_polling
async def test_failed_event_read_makes_no_period(
    hass: HomeAssistant,
    panel: FakePanel,
    clock: FakeTime,  # noqa: F811
) -> None:
    """An event-pointer read that fails is counted under the events group
    and as an event read that failed; the entities stay available."""
    entry = await add_entry(hass, panel)
    with patch.object(
        SmartLivingPanel, "read_events", side_effect=TransportError("gone")
    ):
        for _ in range(10):
            await advance(hass, clock, 1)
        await refresh(hass, entry)  # a full read: its event read fails too
    figures = figures_of(hass, entry)
    assert figures["groups"][PollGroup.EVENTS] == {"ok": 0, "failed": 1}
    assert figures["event_reads_failed"] == 2
    assert figures["groups"][FULL_READ] == {"ok": 2, "failed": 0}
    assert figures["unavailable"]["count"] == 0
    assert state_of(hass, entry, ALARM_PANEL) != STATE_UNAVAILABLE
    await advance(hass, clock, 10)
    assert figures_of(hass, entry)["groups"][PollGroup.EVENTS]["ok"] == 1
    await unload_all(hass)


@pytest.mark.scheduled_polling
async def test_unexpected_error_kind(
    hass: HomeAssistant,
    panel: FakePanel,
    clock: FakeTime,  # noqa: F811
) -> None:
    """An unexpected error in a group read starts a period of its kind."""
    entry = await add_entry(hass, panel)
    with patch.object(SmartLivingPanel, "read_zones", side_effect=RuntimeError("x")):
        await advance(hass, clock, 1)
    [period] = figures_of(hass, entry)["unavailable"]["last"]
    assert (period["group"], period["error"]) == (PollGroup.ZONES, "unexpected")
    await unload_all(hass)


async def test_full_read_after_a_command(
    hass: HomeAssistant, entry: ConfigEntry
) -> None:
    """The read of every group after a command counts as a full read."""
    before = figures_of(hass, entry)["groups"][FULL_READ]["ok"]
    await hass.services.async_call(
        "switch",
        "turn_on",
        {"entity_id": entity_id_for(hass, entry, ("switch", "_area_switch_3"))},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert figures_of(hass, entry)["groups"][FULL_READ]["ok"] == before + 1
