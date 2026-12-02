"""The panel's events told to Home Assistant: one event entity per group.

Each event logged since the last read is told once, oldest first, on the
entity of its group; the events read at a start or after the log was
cleared are only listed by the event log sensor.
"""

from collections.abc import Callable
import logging
from unittest.mock import patch

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_STATE_CHANGED
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
import pytest

from custom_components.inim_smartliving_alarm.api import (
    MAX_EVENTS_PER_READ,
    LoggedEvent,
    SmartLivingPanel,
)
from custom_components.inim_smartliving_alarm.const import DATA_COORDINATOR, DOMAIN
from custom_components.inim_smartliving_alarm.event_log import (
    ENDED_SUFFIX,
    group_event_types,
)
from custom_components.inim_smartliving_alarm.protocol.commands import ArmMode
from custom_components.inim_smartliving_alarm.protocol.event_types import (
    EVENT_GROUPS,
    EVENT_TYPES,
    EventGroup,
    event_group,
    fires_end,
)
from custom_components.inim_smartliving_alarm.protocol.events import (
    EventPointers,
    decode_event_record,
    events_written_since,
    ring_restarted,
)
from custom_components.inim_smartliving_alarm.protocol.model import (
    SMARTLIVING_1050_FW6,
)
from custom_components.inim_smartliving_alarm.transport.base import TransportError

from .event_texts import BundledTexts
from .fake_panel import FakePanel, const as c
from .fake_panel.state import EventRecord
from .test_config_flow import unload_all
from .test_polling import FakeTime, advance, clock  # noqa: F401  (a fixture)

NOT_FIRED = {
    6, 14, 15, 16, 18, 27, 28, 29, 31, 34, 65, 67, 68, 70, 71, 95, 96, 97,
    *range(105, 114),
}  # fmt: skip


# ---------------------------------------------------------------- protocol


def test_every_code_is_placed() -> None:
    """Every code is in one group, or deliberately only listed."""
    for kind in EVENT_TYPES:
        assert (event_group(kind.code) is None) == (kind.code in NOT_FIRED), kind
    assert event_group(None) is None


@pytest.mark.parametrize(
    ("code", "ends"),
    [(0, True), (2, True), (3, True), (32, False), (33, False), (101, False),
     (1, True), (39, True), (5, True), (10, False), (12, False), (21, False),
     (66, True)],
)  # fmt: skip
def test_which_ends_are_told(code: int, ends: bool) -> None:
    """Zone, area and perimeter alarms, tamper, faults, bypass and
    programming mode tell their end; panic, emergency keys, cameras and
    arming do not (the panel logs an arming as the end of the last
    disarming)."""
    assert fires_end(code) is ends


@pytest.mark.parametrize(
    ("head", "tail", "after", "restarted"),
    [
        (10, 0, 5, False),  # written since
        (10, 0, 9, False),  # nothing new
        (3, 0, 9, True),  # cleared, then 3 written
        (0, 0, 9, True),  # cleared, empty
        (3, 5, 900, False),  # wrapped: a restart cannot be told
        # The first wrap, before or after the panel sets the tail: going round
        (2, 0, 998, False),
        (0, 0, 999, False),
        (2, 3, 998, False),
        # Cleared near the end of the ring, head past the window: a clear
        (60, 0, 998, True),
    ],
)
def test_ring_restarted(head: int, tail: int, after: int, restarted: bool) -> None:
    pointers = EventPointers(head, tail)
    assert ring_restarted(pointers, SMARTLIVING_1050_FW6, after, 50) is restarted


@pytest.mark.parametrize(
    ("head", "tail", "after", "written"),
    [
        (10, 0, 5, 4),
        (10, 0, 9, 0),
        (2, 3, 998, 3),  # across the end: 999, 0, 1
        (2, 0, 998, 3),  # the same before the panel marks the ring wrapped
        (0, 0, 998, 1),  # the head just back to 0: 999
        (10, 0, 1000, 0),  # not a ring index
    ],
)
def test_events_written_since(head: int, tail: int, after: int, written: int) -> None:
    pointers = EventPointers(head, tail)
    assert events_written_since(pointers, SMARTLIVING_1050_FW6, after) == written


def test_event_types_have_texts_in_both_languages() -> None:
    """Every event type of every entity has its own text in English and
    Italian, the end with the panel's word for it."""
    import json

    from .test_event_decoding import COMPONENT

    for language, ended in (("en", " (ended)"), ("it", " (ripristino)")):
        strings = json.loads(
            (COMPONENT / "translations" / f"{language}.json").read_text("utf-8")
        )
        for group in EventGroup:
            entity = strings["entity"]["event"][f"events_{group.value}"]
            states = entity["state_attributes"]["event_type"]["state"]
            assert sorted(states) == sorted(group_event_types(group))
            texts = BundledTexts(language)
            for event_type, text in states.items():
                key = event_type.removesuffix(ENDED_SUFFIX)
                name = texts(f"event_{key}")
                assert text == (name + ended if event_type != key else name)


# ------------------------------------------------------------- event_log


def record(code: int, *, on: bool = True, agent=0xFF, location=0xFF, areas=0) -> bytes:
    """A raw 9-byte record (a fixed time)."""
    return (
        bytes.fromhex("bc03602f")
        + areas.to_bytes(2, "little")
        + bytes((agent, location, (0x80 if on else 0) | code))
    )


def trigger(raw: bytes, config: dict | None = None):
    from custom_components.inim_smartliving_alarm.event_log import EventLog

    texts = BundledTexts()
    event = decode_event_record(raw, SMARTLIVING_1050_FW6)
    return EventLog(config or {}, SMARTLIVING_1050_FW6, texts, texts).trigger(
        LoggedEvent(0, raw, event), None
    )


def test_trigger_of_an_alarm_and_its_end() -> None:
    started = trigger(record(0, agent=36, areas=0b100))
    assert started.group is EventGroup.ALARMS
    assert started.event_type == "zone_alarm"
    assert set(started.attributes) == {
        "code",
        "zone",
        "zone_number",
        "areas",
        "area_numbers",
        "panel_time",
    }
    assert started.attributes["code"] == 0
    assert started.attributes["zone_number"] == 37
    assert started.attributes["area_numbers"] == [3]
    assert len(started.attributes["areas"]) == 1
    assert started.attributes["panel_time"].startswith("2025-")
    ended = trigger(record(0, on=False, agent=36, areas=0b100))
    assert ended.event_type == "zone_alarm_ended"


def test_trigger_leaves_out_texts_and_raw_bytes() -> None:
    told = trigger(record(10, agent=0, location=0xFE, areas=0b1)).attributes
    assert told["via"] == "remote"
    assert told["authorized_by"] == "Master Code"
    for key in ("description", "description_local", "raw_hex_data",
                "authorized_id", "device_id", "affected_areas", "event", "ended"):  # fmt: skip
        assert key not in told


def test_not_told() -> None:
    assert trigger(record(14, areas=1)) is None  # exit time: only listed
    assert trigger(record(10, on=False, areas=1)) is None  # an arming's end


def test_automatic_bypass() -> None:
    """#82: a zone the panel bypassed by itself at arming."""
    told = trigger(record(5, agent=36, location=0xFF, areas=0b100))
    assert told.group is EventGroup.BYPASS
    assert told.event_type == "zone_bypassed"
    assert told.attributes["via"] == "automatic"
    assert told.attributes["zone_number"] == 37


def test_detector_dusty_is_a_fault_type() -> None:
    assert "detector_dusty" in group_event_types(EventGroup.FAULTS)
    assert "detector_dusty_ended" in group_event_types(EventGroup.FAULTS)


def test_every_grouped_type_is_declared() -> None:
    for code, group in EVENT_GROUPS.items():
        assert EVENT_TYPES[code].key in group_event_types(group)


# -------------------------------------------------------------- the entities


def log(
    panel: FakePanel,
    code: int,
    *,
    on: bool = True,
    agent: int = 0,
    location: int = c.LOCATION_NETWORK,
    areas: int = 0b1,
) -> None:
    """Write one record at the ring's head, one second after the last."""
    state = panel.state
    state.clock += 1
    state.events[state.event_head] = EventRecord(
        timestamp=state.clock,
        areas=areas,
        agent=agent,
        location=location,
        code=(c.EVENT_ACTIVATION if on else 0) | code,
    )
    state.event_head = (state.event_head + 1) % state.layout.event_ring_size


def capture(hass: HomeAssistant, entry: ConfigEntry) -> list[tuple[str, str, dict]]:
    """Every event told by the entry's event entities: (group, type, data)."""
    registry = er.async_get(hass)
    groups = {
        registry.async_get_entity_id(
            "event", DOMAIN, f"{entry.entry_id}_events_{group.value}"
        ): group.value
        for group in EventGroup
    }
    told: list[tuple[str, str, dict]] = []

    @callback  # in the order the states are written
    def changed(event: Event) -> None:
        if (group := groups.get(event.data["entity_id"])) is None:
            return
        new = event.data["new_state"]
        if new is None or new.state in ("unknown", "unavailable"):
            return
        if event.data["old_state"] and new.state == event.data["old_state"].state:
            return
        data = {
            k: v
            for k, v in new.attributes.items()
            if k not in ("event_type", "event_types", "friendly_name")
        }
        told.append((group, new.attributes["event_type"], data))

    hass.bus.async_listen(EVENT_STATE_CHANGED, changed)
    return told


async def refresh(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.data[DOMAIN][entry.entry_id][DATA_COORDINATOR].async_refresh()
    await hass.async_block_till_done()


@pytest.fixture
async def told(hass: HomeAssistant, entry: ConfigEntry) -> list:
    return capture(hass, entry)


async def test_six_entities_none_told_at_start(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel
) -> None:
    """The log read at setup is only listed: every entity is still unknown."""
    registry = er.async_get(hass)
    for group in EventGroup:
        entity_id = registry.async_get_entity_id(
            "event", DOMAIN, f"{entry.entry_id}_events_{group.value}"
        )
        assert entity_id == f"event.test_panel_events_{group.value}"
        state = hass.states.get(entity_id)
        assert state.state == "unknown"
        assert state.attributes["event_types"] == group_event_types(group)


async def test_new_events_told_once_oldest_first(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel, told: list
) -> None:
    log(panel, 0, agent=36, areas=0b100)  # zone alarm
    log(panel, 0, on=False, agent=36, areas=0b100)  # restored
    log(panel, 13, agent=0, location=0, areas=0b100)  # reset at keypad 1
    await refresh(hass, entry)
    # each entity's events in the order logged
    assert [kind for group, kind, _ in told if group == "alarms"] == [
        "zone_alarm",
        "zone_alarm_ended",
    ]
    assert [kind for group, kind, _ in told if group == "arming"] == [
        "area_alarm_memory_reset"
    ]
    assert told[0][2]["zone_number"] == 37
    assert told[0][2]["areas"] == ["Area 3"]
    await refresh(hass, entry)  # nothing new
    assert len(told) == 3
    await unload_all(hass)


async def test_arming_ends_are_not_told(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel, told: list
) -> None:
    """An arming and a disarming from Home Assistant: the panel also logs
    the end of the other, which is not told."""
    coordinator = hass.data[DOMAIN][entry.entry_id][DATA_COORDINATOR]
    log(panel, c.EVENT_AREA_DISARMED, on=False, areas=0b100)
    log(panel, c.EVENT_AREA_ARMED, areas=0b100)
    await coordinator.panel.arm_areas({3: ArmMode.DISARM})
    await refresh(hass, entry)
    kinds = [kind for _, kind, _ in told]
    assert "area_armed_in_away_mode" in kinds
    assert not [kind for kind in kinds if kind.endswith(ENDED_SUFFIX)]
    await unload_all(hass)


async def test_automatic_bypass_at_arming(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel, told: list
) -> None:
    """#82: the zone the panel bypassed by itself, with how and where."""
    log(panel, 9, areas=0b100)  # stay arm request
    log(panel, c.EVENT_ZONE_BYPASS, agent=36, location=0xFF, areas=0b100)
    log(panel, 11, areas=0b100)  # armed in stay mode
    await refresh(hass, entry)
    bypass = [data for group, kind, data in told if group == "bypass"]
    assert len(bypass) == 1
    assert bypass[0]["via"] == "automatic"
    assert bypass[0]["zone"] == "Zone 37"
    assert bypass[0]["zone_number"] == 37
    await unload_all(hass)


async def test_failed_poll_tells_them_once(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel, told: list
) -> None:
    """A failed poll after a good one does not tell that poll's events again."""
    log(panel, 0, agent=36, areas=0b100)
    await refresh(hass, entry)
    assert len(told) == 1
    with patch.object(
        SmartLivingPanel, "read_status", side_effect=TransportError("gone")
    ):
        await refresh(hass, entry)
    await refresh(hass, entry)  # back, with nothing new
    assert len(told) == 1
    await unload_all(hass)


async def test_reload_tells_nothing_old(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel
) -> None:
    log(panel, 0, agent=36, areas=0b100)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    told = capture(hass, entry)
    await refresh(hass, entry)
    assert told == []
    log(panel, 1, agent=36, areas=0b100)
    await refresh(hass, entry)
    assert [kind for _, kind, _ in told] == ["terminal_tamper"]
    await unload_all(hass)


async def test_wrap_around(
    hass: HomeAssistant, panel: FakePanel, make_entry: Callable
) -> None:
    """Events across the end of the ring are told in order."""
    panel.state.event_head = c.EVENT_RING_SIZE - 2
    entry = await make_entry()
    told = capture(hass, entry)
    for _ in range(4):
        log(panel, 0, agent=36, areas=0b100)
    assert panel.state.event_head == 2
    await refresh(hass, entry)
    assert len(told) == 4
    times = [data["panel_time"] for _, _, data in told]
    assert times == sorted(times)
    await unload_all(hass)


async def test_backfill_after_a_failed_first_read(
    hass: HomeAssistant, panel: FakePanel, make_entry: Callable
) -> None:
    """When the event log cannot be read at the start, the first read that
    works later is still a start: its events are listed, not told."""
    with patch.object(
        SmartLivingPanel, "read_events", side_effect=TransportError("gone")
    ):
        entry = await make_entry()
    told = capture(hass, entry)
    log(panel, 0, agent=36, areas=0b100)
    await refresh(hass, entry)  # the first read of the log
    assert told == []
    log(panel, 1, agent=36, areas=0b100)
    await refresh(hass, entry)
    assert [kind for _, kind, _ in told] == ["terminal_tamper"]
    await unload_all(hass)


async def test_cleared_log_is_a_fresh_start(
    hass: HomeAssistant,
    entry: ConfigEntry,
    panel: FakePanel,
    told: list,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The installer cleared the log: what it holds now is listed, not told;
    what is logged after that is told."""
    panel.state.events = [None] * c.EVENT_RING_SIZE
    panel.state.event_head = panel.state.event_tail = 0
    log(panel, 0, agent=36, areas=0b100)
    log(panel, 0, agent=36, areas=0b100)
    with caplog.at_level(logging.INFO):
        await refresh(hass, entry)
    assert told == []
    assert "was cleared: its events are listed, not told" in caplog.text
    log(panel, 1, agent=36, areas=0b100)
    await refresh(hass, entry)
    assert [kind for _, kind, _ in told] == ["terminal_tamper"]
    await unload_all(hass)


async def test_cleared_to_empty(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel, told: list
) -> None:
    """Cleared and still empty: what is logged next is told."""
    panel.state.events = [None] * c.EVENT_RING_SIZE
    panel.state.event_head = panel.state.event_tail = 0
    await refresh(hass, entry)
    assert told == []
    log(panel, 0, agent=36, areas=0b100)
    log(panel, 1, agent=36, areas=0b100)
    await refresh(hass, entry)
    assert [kind for _, kind, _ in told] == ["zone_alarm", "terminal_tamper"]
    await unload_all(hass)


async def test_more_than_one_read_can_hold(
    hass: HomeAssistant,
    entry: ConfigEntry,
    panel: FakePanel,
    told: list,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """More events than one read holds: the newest are told, oldest first,
    with a warning."""
    for zone in range(MAX_EVENTS_PER_READ + 5):  # zones 1 to 55
        log(panel, 0, agent=zone, areas=0b1)
    with caplog.at_level(logging.WARNING):
        await refresh(hass, entry)
    assert [data["zone_number"] for _, _, data in told] == list(range(6, 56))
    assert f"{MAX_EVENTS_PER_READ + 5} events were logged" in caplog.text
    assert "the 5 oldest are left out" in caplog.text
    await unload_all(hass)


@pytest.fixture
def make_entry(hass: HomeAssistant, panel: FakePanel) -> Callable:
    from .conftest import add_entry

    async def make() -> ConfigEntry:
        return await add_entry(hass, panel)

    return make


@pytest.mark.parametrize("language", ["en", "it"])
def test_every_event_attribute_is_documented(language: str) -> None:
    """Every key an event can carry is in the docs' table."""
    from custom_components.inim_smartliving_alarm.event_log import ABOUT_KEYS

    from .test_docs_reference import documented_attributes

    possible = {
        "code",
        "via",
        "zone_number",
        "areas",
        "area_numbers",
        "authorized_by",
        "device",
        "number",
        "panel_time",
        *ABOUT_KEYS.values(),
    }
    documented = documented_attributes("event.home_events_alarms", False, language)
    assert possible <= documented, possible - documented


async def test_empty_log_at_the_start(
    hass: HomeAssistant, panel: FakePanel, make_entry: Callable
) -> None:
    """A log empty when Home Assistant starts: its first events are told."""
    panel.state.events = [None] * c.EVENT_RING_SIZE
    panel.state.event_head = panel.state.event_tail = 0
    entry = await make_entry()
    told = capture(hass, entry)
    log(panel, 0, agent=36, areas=0b100)
    await refresh(hass, entry)
    assert [kind for _, kind, _ in told] == ["zone_alarm"]
    await unload_all(hass)


async def test_first_wrap_is_not_a_clear(
    hass: HomeAssistant, panel: FakePanel, make_entry: Callable
) -> None:
    """The ring going round for the first time, even before the panel marks
    it as wrapped: the events across the end are told, in order."""
    panel.state.events = [None] * c.EVENT_RING_SIZE
    panel.state.event_head, panel.state.event_tail = c.EVENT_RING_SIZE - 5, 0
    for _ in range(3):
        log(panel, 0, agent=36, areas=0b100)
    entry = await make_entry()
    told = capture(hass, entry)
    for zone in (1, 2, 3, 4):
        log(panel, 0, agent=zone - 1, areas=0b1)
    panel.state.event_tail = 0  # the tail not set yet
    assert panel.state.event_head == 2  # across the end of the ring
    await refresh(hass, entry)
    assert [data["zone_number"] for _, _, data in told] == [1, 2, 3, 4]
    await unload_all(hass)


async def test_dirty_detector_end_to_end(
    hass: HomeAssistant, panel: FakePanel, make_entry: Callable
) -> None:
    """With the installer's option to report a dirty smoke detector, an
    output fault comes as detector_dusty on Faults, with the zone."""
    state = panel.state
    state.eeprom_extra[state.layout.general_options_address + 4] = b"\x01"
    entry = await make_entry()
    told = capture(hass, entry)
    log(panel, 69, agent=11, location=0xFF, areas=0)
    log(panel, 69, on=False, agent=11, location=0xFF, areas=0)
    await refresh(hass, entry)
    assert [(group, kind) for group, kind, _ in told] == [
        ("faults", "detector_dusty"),
        ("faults", "detector_dusty_ended"),
    ]
    await unload_all(hass)


@pytest.mark.scheduled_polling
async def test_events_told_once_after_a_later_failure(
    hass: HomeAssistant,
    panel: FakePanel,
    make_entry: Callable,
    clock: FakeTime,  # noqa: F811
) -> None:
    """The events group is read, then a later group of the same tick fails:
    the events are told once, with the next good data, also when the events
    group is read again (with nothing new) while the failure lasts."""
    entry = await make_entry()
    told = capture(hass, entry)
    for _ in range(59):  # up to a tick where every group is due
        await advance(hass, clock, 1)
    log(panel, 0, agent=36, areas=0b100)
    reads = len(panel.requests)
    with patch.object(
        SmartLivingPanel, "read_panel_state", side_effect=TransportError("gone")
    ):
        for _ in range(25):  # the events read, then again every 10 s
            await advance(hass, clock, 1)
    assert told == []
    assert len(panel.requests) > reads
    for _ in range(5):
        await advance(hass, clock, 1)  # the panel state read again
    assert [kind for _, kind, _ in told] == ["zone_alarm"]
    for _ in range(10):
        await advance(hass, clock, 1)
    assert len(told) == 1
    await unload_all(hass)
