"""The SmartLAN/SI transport against the fake panel and scripted servers."""

import asyncio
from collections.abc import AsyncGenerator
import logging
import time

import pytest

from custom_components.inim_smartliving_alarm.protocol import registers as reg
from custom_components.inim_smartliving_alarm.protocol.commands import (
    ArmMode,
    arm_areas,
    encode_pin,
)
from custom_components.inim_smartliving_alarm.protocol.config import find_code_index
from custom_components.inim_smartliving_alarm.protocol.errors import (
    ChecksumError,
    ProtocolError,
)
from custom_components.inim_smartliving_alarm.protocol.frames import (
    checksum,
    describe,
    read_ram,
)
from custom_components.inim_smartliving_alarm.protocol.model import (
    SMARTLIVING_1050_FW6 as SL1050,
)
from custom_components.inim_smartliving_alarm.protocol.status import (
    decode_area_status,
)
from custom_components.inim_smartliving_alarm.transport import base as transport_base
from custom_components.inim_smartliving_alarm.transport.base import (
    READ_REPLY_TIMEOUT,
    REPLY_TIMEOUT,
    ConnectError,
    ConnectionLost,
    Priority,
    PriorityLock,
    ReplyTimeout,
    TransportStats,
)
from custom_components.inim_smartliving_alarm.transport.smartlan_si import (
    SmartLanSiTransport,
)

from .conftest import wait_until
from .fake_panel import FakePanel

pytestmark = pytest.mark.usefixtures("socket_enabled")

MODEL = read_ram(reg.MODEL_STRING, 12)
AREAS = read_ram(reg.AREA_STATUS, SL1050.area_status_length)


@pytest.fixture
async def transport(fake_panel: FakePanel) -> AsyncGenerator[SmartLanSiTransport]:
    """Transport to the fake panel, which accepts one client at a time."""
    link = SmartLanSiTransport(fake_panel.host, fake_panel.port, reconnect_pause=0.01)
    yield link
    await link.close()


class ScriptedServer:
    """Answers per connection: 'drop' closes after a request, 'ok' replies
    with the model string (or a correct ack), 'bad_ack' sends a wrong ack."""

    def __init__(self, scripts: list[str]) -> None:
        self.scripts = scripts
        self.connections = 0
        self.requests: list[bytes] = []
        self._server: asyncio.Server | None = None

    async def start(self) -> None:
        self._server = await asyncio.start_server(self._handle, "127.0.0.1", 0)

    async def stop(self) -> None:
        assert self._server is not None
        self._server.close()
        await self._server.wait_closed()

    @property
    def port(self) -> int:
        assert self._server is not None
        return self._server.sockets[0].getsockname()[1]

    async def _handle(self, reader, writer) -> None:
        script = self.scripts[min(self.connections, len(self.scripts) - 1)]
        self.connections += 1
        try:
            while True:
                header = await reader.readexactly(8)
                payload = await reader.readexactly(header[6]) if header[0] == 1 else b""
                self.requests.append(header + payload)
                if script == "drop":
                    break
                if payload:
                    ack = checksum(payload) ^ (0xFF if script == "bad_ack" else 0)
                    writer.write(bytes((ack,)))
                else:
                    data = b"6.07 01050  "
                    writer.write(data + bytes((checksum(data),)))
                await writer.drain()
        except asyncio.IncompleteReadError:
            pass
        finally:
            writer.close()


@pytest.fixture
async def scripted(socket_enabled: None) -> AsyncGenerator[ScriptedServer]:
    """A scripted server; tests set its scripts."""
    server = ScriptedServer(["ok"])
    await server.start()
    yield server
    await server.stop()


# ------------------------------------------------------------ normal use


async def test_one_connection_for_everything(
    transport: SmartLanSiTransport, fake_panel: FakePanel
) -> None:
    """Reads, long EEPROM reads and status all share one connection."""
    assert await transport.read(MODEL, 12) == b"6.07 01050  "
    status = decode_area_status(await transport.read(AREAS, 16), SL1050)
    assert status.armed == frozenset()
    async with transport.session() as session:
        table = await session.read_eeprom(SL1050.pin_table, SL1050.pin_table_length)
    assert find_code_index(table, "4321", SL1050) == 1

    assert transport.connections_opened == 1
    assert fake_panel.connections == 1
    assert fake_panel.rejected_connections == 0


async def test_replies_sent_in_pieces(
    transport: SmartLanSiTransport, fake_panel: FakePanel
) -> None:
    """A reply arriving in several pieces is read whole."""
    fake_panel.fragment_replies = True
    fake_panel.fragment_delay = 0.005
    assert await transport.read(MODEL, 12) == b"6.07 01050  "


async def test_command_and_result(
    transport: SmartLanSiTransport, fake_panel: FakePanel
) -> None:
    """A command is acknowledged and its result read from the panel."""
    result = await transport.command(arm_areas("1234", {3: ArmMode.AWAY}, SL1050))
    assert result.ok
    assert fake_panel.state.armed_areas() == [3]

    refused = await transport.command(arm_areas("9999", {4: ArmMode.AWAY}, SL1050))
    assert not refused.ok
    assert refused.reason == "invalid_code"
    assert fake_panel.state.armed_areas() == [3]


async def test_commands_go_ahead_of_waiting_polls(
    transport: SmartLanSiTransport, fake_panel: FakePanel
) -> None:
    """A command waiting with polls is sent before them."""
    fake_panel.reply_delay = 0.5
    first = asyncio.create_task(transport.read(MODEL, 12))
    # The first poll holds the connection while the others queue up
    await wait_until(lambda: len(fake_panel.requests) == 1)
    polls = [asyncio.create_task(transport.read(AREAS, 16)) for _ in range(2)]
    for _ in range(3):
        await asyncio.sleep(0)  # each poll reaches the lock
    assert len(fake_panel.requests) == 1
    command = asyncio.create_task(
        transport.command(arm_areas("1234", {3: ArmMode.AWAY}, SL1050))
    )
    await asyncio.gather(first, *polls, command)

    order = [
        "write" if request.write else hex(request.address)
        for request in fake_panel.requests
    ]
    assert order == ["0x4000", "write", "0x2004", "0x2000", "0x2000"]


# ------------------------------------------------------------- connection


async def test_idle_connection_is_replaced(fake_panel: FakePanel) -> None:
    """A connection idle for too long is replaced before the next request."""
    link = SmartLanSiTransport(fake_panel.host, fake_panel.port, idle_reconnect=0.1)
    await link.read(MODEL, 12)
    await asyncio.sleep(0.2)  # longer than idle_reconnect
    await link.read(MODEL, 12)  # after the default pause, the old one is gone
    await link.close()
    assert link.connections_opened == 2
    assert fake_panel.rejected_connections == 0


async def test_board_closing_an_idle_connection(socket_enabled: None) -> None:
    """A connection the board closed is reopened transparently."""
    panel = FakePanel(idle_timeout=0.1)
    await panel.start()
    link = SmartLanSiTransport(panel.host, panel.port, reconnect_pause=0.01)
    try:
        await link.read(MODEL, 12)
        await asyncio.sleep(0.3)  # the panel closes the silent connection
        assert await link.read(MODEL, 12) == b"6.07 01050  "
    finally:
        await link.close()
        await panel.stop()
    assert link.connections_opened == 2


async def test_pause_before_reconnecting(
    fake_panel: FakePanel, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A new connection waits for the pause after the previous close."""
    opened: list[float] = []
    open_connection = asyncio.open_connection

    async def record(*args, **kwargs):
        opened.append(time.monotonic())
        return await open_connection(*args, **kwargs)

    monkeypatch.setattr(asyncio, "open_connection", record)
    link = SmartLanSiTransport(fake_panel.host, fake_panel.port, reconnect_pause=0.2)
    await link.read(MODEL, 12)
    await link.close()
    closed = time.monotonic()
    await link.read(MODEL, 12)
    await link.close()
    assert opened[1] - closed >= 0.2 - 0.01


async def test_pause_applies_to_a_new_transport(fake_panel: FakePanel) -> None:
    """A second transport to the same board also waits after a close."""
    first = SmartLanSiTransport(fake_panel.host, fake_panel.port, reconnect_pause=0.2)
    await first.read(MODEL, 12)
    await first.close()
    closed = time.monotonic()
    second = SmartLanSiTransport(fake_panel.host, fake_panel.port, reconnect_pause=0.2)
    await second.read(MODEL, 12)
    await second.close()
    assert second.connections_opened == 1
    assert time.monotonic() - closed >= 0.2 - 0.01


async def test_read_repeated_once_after_a_drop(scripted: ScriptedServer) -> None:
    """A read whose connection is dropped is repeated on a new connection."""
    scripted.scripts = ["drop", "ok"]
    link = SmartLanSiTransport("127.0.0.1", scripted.port, reconnect_pause=0.01)
    assert await link.read(MODEL, 12) == b"6.07 01050  "
    await link.close()
    assert scripted.connections == 2


async def test_read_gives_up_after_two_drops(scripted: ScriptedServer) -> None:
    """A read is repeated only once."""
    scripted.scripts = ["drop"]
    link = SmartLanSiTransport("127.0.0.1", scripted.port, reconnect_pause=0.01)
    with pytest.raises(ConnectionLost):
        await link.read(MODEL, 12)
    assert scripted.connections == 2


async def test_command_is_never_repeated(scripted: ScriptedServer) -> None:
    """A command whose connection drops is reported, not sent again."""
    scripted.scripts = ["drop", "ok"]
    link = SmartLanSiTransport("127.0.0.1", scripted.port, reconnect_pause=0.01)
    with pytest.raises(ConnectionLost):
        await link.command(arm_areas("1234", {3: ArmMode.AWAY}, SL1050))
    await link.close()
    assert [request[0] for request in scripted.requests] == [0x01]


async def test_wrong_ack_closes_the_connection(scripted: ScriptedServer) -> None:
    """A wrong acknowledgement is an error and the connection is dropped."""
    scripted.scripts = ["bad_ack"]
    link = SmartLanSiTransport("127.0.0.1", scripted.port, reconnect_pause=0.01)
    with pytest.raises(ProtocolError):
        await link.command(arm_areas("1234", {3: ArmMode.AWAY}, SL1050))
    assert not link.connected


async def test_reply_timeout(
    transport: SmartLanSiTransport, fake_panel: FakePanel
) -> None:
    """A reply late on the first try and on the repeat times out, the
    connection is dropped and the next read works."""
    transport.read_reply_timeout = 0.1
    fake_panel.single_client = False  # the late replies are still on their way
    fake_panel.reply_delay = 0.3
    with pytest.raises(ReplyTimeout):
        await transport.read(MODEL, 12)
    assert not transport.connected
    assert transport.connections_opened == 2
    fake_panel.reply_delay = 0
    await wait_until(lambda: not fake_panel.has_client)  # done with the old one
    assert await transport.read(MODEL, 12) == b"6.07 01050  "


async def test_bad_checksum(
    transport: SmartLanSiTransport, fake_panel: FakePanel
) -> None:
    """A corrupted reply raises and the connection is dropped."""
    fake_panel.corrupt_replies = 1
    with pytest.raises(ChecksumError):
        await transport.read(MODEL, 12)
    assert not transport.connected
    await wait_until(lambda: not fake_panel.has_client)  # done with the old one
    assert await transport.read(MODEL, 12) == b"6.07 01050  "


async def test_unreachable_panel(refused_port: int) -> None:
    """Without a listener the connection attempts fail with ConnectError."""
    link = SmartLanSiTransport(
        "127.0.0.1", refused_port, connect_attempts=2, reconnect_pause=0.05
    )
    started = time.monotonic()
    with pytest.raises(ConnectError):
        await link.read(MODEL, 12)
    assert time.monotonic() - started >= 0.05


# ------------------------------------------------------------------ logging

LOGGER = "custom_components.inim_smartliving_alarm.transport.base"


async def test_debug_log_masks_the_pin(
    transport: SmartLanSiTransport, caplog: pytest.LogCaptureFixture
) -> None:
    """Commands are logged without the PIN or its checksum."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    await transport.command(arm_areas("1234", {3: ArmMode.AWAY}, SL1050))
    assert "** ** ** ** ** ** | 00 01 00 00" in caplog.text
    assert "01 02 03 04" not in caplog.text
    assert "<- acknowledged" in caplog.text
    assert "<- 00 00" in caplog.text  # command result: success


async def test_debug_log_of_reads(
    transport: SmartLanSiTransport, caplog: pytest.LogCaptureFixture
) -> None:
    """Replies are logged, except those of sensitive reads."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    await transport.read(MODEL, 12)
    assert "<- 36 2e 30 37" in caplog.text
    async with transport.session() as session:
        await session.read_eeprom(
            SL1050.pin_table, SL1050.pin_table_length, sensitive=True
        )
    assert "01 02 03 04" not in caplog.text
    assert "<- 251 bytes, not logged" in caplog.text


# ------------------------------------------------- statistics and trace


async def test_trace_never_holds_the_pin(transport: SmartLanSiTransport) -> None:
    """The kept exchanges mask the PIN, keep acks as words and sensitive
    replies as their length."""
    await transport.command(arm_areas("1234", {3: ArmMode.AWAY}, SL1050))
    async with transport.session() as session:
        await session.read_eeprom(
            SL1050.pin_table, SL1050.pin_table_length, sensitive=True
        )
    trace = list(transport.stats.trace)
    text = repr(trace)
    assert "01 02 03 04" not in text
    assert "010203" not in text
    command = trace[0]
    assert "** ** ** ** ** **" in command["request"]
    assert command["reply"] == "acknowledged"
    assert trace[1]["reply"] == "00 00"  # the command result
    assert all(t["reply"].endswith("bytes, not kept") for t in trace[2:])


async def test_statistics(
    transport: SmartLanSiTransport, fake_panel: FakePanel
) -> None:
    """Counters, timings, command results and the last failures."""
    await transport.read(MODEL, 12)
    await transport.command(arm_areas("1234", {3: ArmMode.AWAY}, SL1050))
    transport.read_reply_timeout = 0.1
    fake_panel.drop_replies = 2  # the read and its repeat
    with pytest.raises(ReplyTimeout):
        await transport.read(MODEL, 12)
    stats = transport.stats.as_dict()
    counters = stats["counters"]
    assert counters["requests"] == 5
    assert counters["connects"] == 2
    assert counters["timeout"] == 2
    assert counters["reads_repeated_after_timeout"] == 1
    assert counters["repeated_reads_failed"] == 1
    assert stats["command_results"] == {"ok": 1}
    assert stats["round_trip"]["count"] == 3
    assert stats["connect"]["count"] == 2
    assert sum(stats["reply_times"].values()) == 3
    assert "last_errors" not in stats
    failures = stats["last_failures"]
    assert [f["error"] for f in failures] == ["timeout", "timeout"]
    assert all(f["request"] == describe(MODEL) for f in failures)
    assert all(f["ms"] >= 100 for f in failures)
    assert all(set(f) == {"time", "request", "ms", "error"} for f in failures)
    assert transport.stats.trace[-1]["error"] == "timeout"


def test_reply_time_bands() -> None:
    """Replies are counted by how long they took; every band is shown,
    in order, from under 50 ms to 3 s or more."""
    stats = TransportStats()
    assert list(stats.as_dict()["reply_times"]) == [
        "under_50_ms",
        "under_100_ms",
        "under_200_ms",
        "under_500_ms",
        "under_1_s",
        "under_2_s",
        "under_3_s",
        "3_s_or_more",
    ]
    assert set(stats.as_dict()["reply_times"].values()) == {0}
    for seconds in (0.01, 0.049, 0.05, 0.15, 0.3, 0.7, 1.4, 2.5, 3.0, 4.9):
        stats.exchange(MODEL, b"\x00" * 13, seconds, keep_reply=True)
    # A request without a reply counts in no band
    stats.exchange(MODEL, None, 3.0, keep_reply=False, error="timeout")
    assert stats.as_dict()["reply_times"] == {
        "under_50_ms": 2,
        "under_100_ms": 1,
        "under_200_ms": 1,
        "under_500_ms": 1,
        "under_1_s": 1,
        "under_2_s": 1,
        "under_3_s": 1,
        "3_s_or_more": 2,
    }


def test_last_failures_keep_ten() -> None:
    """Only the last 10 failed requests are kept, oldest first."""
    stats = TransportStats()
    for number in range(12):
        stats.exchange(MODEL, None, number / 1000, keep_reply=False, error="timeout")
    failures = stats.as_dict()["last_failures"]
    assert len(failures) == 10
    assert [f["ms"] for f in failures] == [float(n) for n in range(2, 12)]


async def test_failed_command_kept_with_the_pin_masked(
    scripted: ScriptedServer,
) -> None:
    """A command with a wrong acknowledgement is kept as a failure with its
    PIN masked and no reply bytes."""
    scripted.scripts = ["bad_ack"]
    link = SmartLanSiTransport("127.0.0.1", scripted.port, reconnect_pause=0.01)
    with pytest.raises(ProtocolError):
        await link.command(arm_areas("1234", {3: ArmMode.AWAY}, SL1050))
    failures = link.stats.as_dict()["last_failures"]
    assert [f["error"] for f in failures] == ["wrong_ack"]
    assert "** ** ** ** ** **" in failures[0]["request"]
    assert "reply" not in failures[0]
    text = repr(failures)
    assert encode_pin("1234").hex(" ") not in text
    assert encode_pin("1234").hex() not in text


async def test_bad_checksum_kept_without_the_reply(
    transport: SmartLanSiTransport, fake_panel: FakePanel
) -> None:
    """A reply with a wrong checksum is kept as a failure, without its
    bytes."""
    fake_panel.corrupt_replies = 1
    with pytest.raises(ChecksumError):
        await transport.read(MODEL, 12)
    failures = transport.stats.as_dict()["last_failures"]
    assert [(f["request"], f["error"]) for f in failures] == [
        (describe(MODEL), "checksum_error")
    ]
    assert "reply" not in failures[0]
    # Not a repeat: nothing counted as a repeated read that failed
    assert transport.stats.counters["repeated_reads_failed"] == 0


async def test_failed_repeat_after_a_lost_connection(
    scripted: ScriptedServer,
) -> None:
    """A read whose connection is lost twice counts as a repeat that
    failed; one that went through on its repeat does not."""
    scripted.scripts = ["drop", "ok"]
    link = SmartLanSiTransport("127.0.0.1", scripted.port, reconnect_pause=0.01)
    await link.read(MODEL, 12)
    assert link.stats.counters["repeated_reads"] == 1
    assert link.stats.counters["repeated_reads_failed"] == 0
    await link.close()
    scripted.scripts = ["drop"]
    scripted.connections = 0
    with pytest.raises(ConnectionLost):
        await link.read(MODEL, 12)
    assert link.stats.counters["repeated_reads"] == 2
    assert link.stats.counters["repeated_reads_failed"] == 1
    failures = link.stats.as_dict()["last_failures"]
    assert [f["error"] for f in failures] == ["connection_lost"] * 3


async def test_connect_failures_kept(refused_port: int) -> None:
    """A failed connection attempt is kept as a failure with no request."""
    link = SmartLanSiTransport(
        "127.0.0.1", refused_port, connect_attempts=2, reconnect_pause=0.01
    )
    with pytest.raises(ConnectError):
        await link.read(MODEL, 12)
    failures = link.stats.as_dict()["last_failures"]
    assert [f["error"] for f in failures] == ["connect_failure"] * 2
    assert all(f["request"] is None and f["ms"] is not None for f in failures)
    assert "127.0.0.1" not in repr(link.stats.as_dict())


async def test_the_trace_keeps_the_last_exchanges(
    transport: SmartLanSiTransport,
) -> None:
    """Only the last 30 exchanges are kept."""
    for _ in range(35):
        await transport.read(MODEL, 12)
    assert len(transport.stats.trace) == 30
    assert transport.stats.counters["requests"] == 35


async def test_cancelled_read_closes_the_connection(
    transport: SmartLanSiTransport, fake_panel: FakePanel
) -> None:
    """The reply of a cancelled read is never taken for the next one's."""
    other = read_ram(reg.AREA_STATUS, 12)
    expected = await transport.read(other, 12)
    assert expected != b"6.07 01050  "
    # The late reply is still on its way on the first connection
    fake_panel.single_client = False
    fake_panel.reply_delay = 0.2
    start = len(fake_panel.requests)
    task = asyncio.create_task(transport.read(MODEL, 12))
    await wait_until(lambda: len(fake_panel.requests) > start)  # the reply is late
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert not transport.connected

    fake_panel.reply_delay = 0.0
    assert await transport.read(other, 12) == expected
    assert transport.connections_opened == 2
    assert transport.stats.counters["cancelled"] == 1
    assert transport.stats.counters["reads_repeated_after_timeout"] == 0
    assert transport.stats.trace[-2]["error"] == "cancelled"


# ------------------------------------------------------------ lost replies


def lost_reply_link(panel: FakePanel, **options: float) -> SmartLanSiTransport:
    """A transport with short reply timeouts, for replies that never come."""
    options = {"read_reply_timeout": 0.2, "reconnect_pause": 0.05, **options}
    return SmartLanSiTransport(panel.host, panel.port, **options)


def ignore_second_connection_attempt(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """Leave the second connection attempt unanswered, as a board that
    ignores it; returns the attempts made so far (one item per attempt)."""
    open_connection = asyncio.open_connection
    attempts: list[int] = []

    async def second_ignored(*args, **kwargs):
        attempts.append(len(attempts) + 1)
        if len(attempts) == 2:
            await asyncio.sleep(3600)
        return await open_connection(*args, **kwargs)

    monkeypatch.setattr(asyncio, "open_connection", second_ignored)
    return attempts


def test_reply_timeouts() -> None:
    """A read waits 3 s for its reply, a write 5 s for its acknowledgement."""
    link = SmartLanSiTransport("192.0.2.1", 5004)
    assert link.read_reply_timeout == READ_REPLY_TIMEOUT == 3.0
    assert link.reply_timeout == REPLY_TIMEOUT == 5.0


async def test_read_repeated_after_a_lost_reply(
    fake_panel: FakePanel, caplog: pytest.LogCaptureFixture
) -> None:
    """A read left without a reply is sent again on a new connection."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    link = lost_reply_link(fake_panel)
    fake_panel.drop_replies = 1
    assert await link.read(MODEL, 12) == b"6.07 01050  "
    await link.close()
    assert [request.raw for request in fake_panel.requests] == [MODEL, MODEL]
    assert link.connections_opened == 2
    assert fake_panel.connections == 2
    assert link.stats.counters["reads_repeated_after_timeout"] == 1
    assert link.stats.counters["timeout"] == 1
    assert "No reply within 0.2 s; repeating the read on a new connection" in (
        caplog.text
    )


async def test_read_fails_after_two_lost_replies(fake_panel: FakePanel) -> None:
    """A read is repeated only once."""
    link = lost_reply_link(fake_panel)
    fake_panel.drop_replies = 2
    with pytest.raises(ReplyTimeout):
        await link.read(MODEL, 12)
    assert not link.connected
    assert len(fake_panel.requests) == 2
    assert link.connections_opened == 2
    assert link.stats.counters["reads_repeated_after_timeout"] == 1
    await wait_until(lambda: not fake_panel.has_client)
    assert await link.read(MODEL, 12) == b"6.07 01050  "  # the next one works
    await link.close()


async def test_slow_reply_is_repeated(fake_panel: FakePanel) -> None:
    """A reply slower than the read reply timeout counts as lost: the read
    is repeated, and the late reply is never taken for the repeat's."""
    other = read_ram(reg.AREA_STATUS, 12)
    link = lost_reply_link(fake_panel)
    expected = await link.read(other, 12)
    fake_panel.single_client = False  # the late reply is still on its way
    fake_panel.reply_delay = 0.4
    task = asyncio.create_task(link.read(MODEL, 12))
    await wait_until(lambda: len(fake_panel.requests) == 2)
    fake_panel.reply_delay = 0.0  # the repeat is answered at once
    assert await task == b"6.07 01050  "
    await asyncio.sleep(0.3)  # the late reply arrives, on the old connection
    assert await link.read(other, 12) == expected
    await link.close()
    assert link.connections_opened == 2
    assert link.stats.counters["reads_repeated_after_timeout"] == 1


async def test_reply_within_the_timeout_is_not_repeated(
    fake_panel: FakePanel,
) -> None:
    """A slow reply that comes within the read reply timeout is taken."""
    link = lost_reply_link(fake_panel, read_reply_timeout=0.5)
    fake_panel.reply_delay = 0.25
    assert await link.read(MODEL, 12) == b"6.07 01050  "
    await link.close()
    assert len(fake_panel.requests) == 1
    assert link.connections_opened == 1
    assert link.stats.counters["reads_repeated_after_timeout"] == 0


async def test_write_waits_with_its_own_timeout(fake_panel: FakePanel) -> None:
    """A write's acknowledgement may take longer than a read's reply."""
    link = lost_reply_link(fake_panel, read_reply_timeout=0.1, reply_timeout=1.0)
    fake_panel.reply_delay = 0.3
    command = arm_areas("1234", {3: ArmMode.AWAY}, SL1050)
    async with link.session(Priority.COMMAND) as session:
        await session.write(command.frame, command.payload)
    await link.close()
    assert fake_panel.state.armed_areas() == [3]


async def test_write_with_a_lost_ack_is_never_repeated(
    fake_panel: FakePanel,
) -> None:
    """A command whose acknowledgement is lost is reported, not sent again:
    the panel may have carried it out."""
    link = lost_reply_link(fake_panel, reply_timeout=0.2)
    fake_panel.drop_replies = 1
    with pytest.raises(ReplyTimeout):
        await link.command(arm_areas("1234", {3: ArmMode.AWAY}, SL1050))
    await link.close()
    assert [request.write for request in fake_panel.requests] == [True]
    assert fake_panel.state.armed_areas() == [3]  # carried out all the same
    assert link.connections_opened == 1
    assert link.stats.counters["reads_repeated_after_timeout"] == 0


async def test_sensitive_read_repeated_and_not_logged(
    fake_panel: FakePanel, caplog: pytest.LogCaptureFixture
) -> None:
    """The PIN table is read again like any read; its reply stays unlogged."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    link = lost_reply_link(fake_panel)
    fake_panel.drop_replies = 1
    async with link.session() as session:
        table = await session.read_eeprom(
            SL1050.pin_table, SL1050.pin_table_length, sensitive=True
        )
    await link.close()
    assert find_code_index(table, "4321", SL1050) == 1
    assert link.stats.counters["reads_repeated_after_timeout"] == 1
    assert "repeating the read on a new connection" in caplog.text
    assert "<- 251 bytes, not logged" in caplog.text
    secret = table[:8].hex(" ")
    assert secret not in caplog.text
    assert secret not in repr(list(link.stats.trace))


async def test_shared_repeat_uses_the_brief_connect(
    fake_panel: FakePanel, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With the board shared, the repeat connects as every shared request
    does: one attempt with the brief timeout."""
    monkeypatch.setattr(transport_base, "BRIEF_CONNECT_TIMEOUT", 0.2)
    link = lost_reply_link(fake_panel)
    link.shared = True
    fake_panel.drop_replies = 1
    assert await link.read(MODEL, 12) == b"6.07 01050  "
    assert link.stats.counters["reads_repeated_after_timeout"] == 1
    await link.close()

    await wait_until(lambda: not fake_panel.has_client)
    attempts = ignore_second_connection_attempt(monkeypatch)
    fake_panel.drop_replies = 1
    started = time.monotonic()
    with pytest.raises(ConnectError):
        await link.read(MODEL, 12)
    assert time.monotonic() - started < 2  # not three attempts of 5 s
    assert len(attempts) == 2  # the read's connection, one for the repeat
    assert link.stats.counters["reads_repeated_after_timeout"] == 2


async def test_repeat_connects_after_an_ignored_attempt(
    fake_panel: FakePanel, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The repeat connects the usual way: a board that ignores one
    connection attempt after the lost reply is reached on the next."""
    link = lost_reply_link(fake_panel, connect_timeout=0.2)
    attempts = ignore_second_connection_attempt(monkeypatch)
    fake_panel.drop_replies = 1
    assert await link.read(MODEL, 12) == b"6.07 01050  "
    await link.close()
    assert len(attempts) == 3
    assert link.stats.counters["connect_failures"] == 1
    assert link.stats.counters["reads_repeated_after_timeout"] == 1


# ------------------------------------------------------------ priority lock


async def test_priority_lock_order() -> None:
    """Waiters are served by priority, then in arrival order."""
    lock = PriorityLock()
    order: list[str] = []

    async def take(name: str, priority: Priority) -> None:
        await lock.acquire(priority)
        order.append(name)
        await asyncio.sleep(0)
        lock.release()

    await lock.acquire(Priority.POLL)
    tasks = [
        asyncio.create_task(take("poll 1", Priority.POLL)),
        asyncio.create_task(take("command 1", Priority.COMMAND)),
        asyncio.create_task(take("poll 2", Priority.POLL)),
        asyncio.create_task(take("command 2", Priority.COMMAND)),
    ]
    await asyncio.sleep(0)
    lock.release()
    await asyncio.gather(*tasks)
    assert order == ["command 1", "command 2", "poll 1", "poll 2"]
    assert not lock.locked


async def test_priority_lock_cancelled_waiter() -> None:
    """A cancelled waiter neither blocks the lock nor keeps it."""
    lock = PriorityLock()
    await lock.acquire(Priority.POLL)
    waiting = asyncio.create_task(lock.acquire(Priority.COMMAND))
    await asyncio.sleep(0)
    waiting.cancel()
    with pytest.raises(asyncio.CancelledError):
        await waiting
    lock.release()
    assert not lock.locked

    # cancelled right after the lock was handed over: it is released again
    await lock.acquire(Priority.POLL)
    handed = asyncio.create_task(lock.acquire(Priority.POLL))
    await asyncio.sleep(0)
    lock.release()
    handed.cancel()
    with pytest.raises(asyncio.CancelledError):
        await handed
    assert not lock.locked
