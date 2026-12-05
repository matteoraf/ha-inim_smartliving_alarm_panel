"""The configuration check: when it runs, what it compares, its repair issue
and the issue's fix."""

import contextlib
import logging
from typing import Any
from unittest.mock import patch

from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntry, ConfigEntryState
from homeassistant.core import HassJob, HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
import pytest

from custom_components.inim_smartliving_alarm import config_check
from custom_components.inim_smartliving_alarm.api import SmartLivingPanel
from custom_components.inim_smartliving_alarm.config_check import (
    CHECK_DELAY,
    CHECK_INTERVAL,
    RECENT,
    CheckResult,
    CheckTrigger,
    change_words,
)
from custom_components.inim_smartliving_alarm.const import (
    DATA_COORDINATOR,
    DATA_INITIAL_PANEL_CONFIG,
    DOMAIN,
)
from custom_components.inim_smartliving_alarm.coordinator import (
    InimDataUpdateCoordinator,
)
from custom_components.inim_smartliving_alarm.stored_config import (
    AREA_LABELS,
    BLOCKS,
    GENERAL_OPTIONS,
    MODEL_STRING,
    SCENARIO_RECORDS,
    ZONE_LABELS,
    area_names,
    changed_blocks,
)
from custom_components.inim_smartliving_alarm.transport.base import TransportError

from .conftest import add_entry
from .fake_panel import FakePanel, const as c
from .test_panel_events import log, refresh
from .test_polling import FakeTime, advance, clock  # noqa: F401  (a fixture)
from .test_reconfigure_refresh import registry_entry, reread

pytestmark = pytest.mark.usefixtures("socket_enabled")

PROGRAMMING_MODE = 66


def coordinator_of(
    hass: HomeAssistant, entry: ConfigEntry
) -> InimDataUpdateCoordinator:
    return hass.data[DOMAIN][entry.entry_id][DATA_COORDINATOR]


def changed_issue(hass: HomeAssistant, entry: ConfigEntry) -> ir.IssueEntry | None:
    return ir.async_get(hass).async_get_issue(
        DOMAIN, f"configuration_changed_{entry.entry_id}"
    )


def rename_area_1(panel: FakePanel, name: str = "Renamed") -> None:
    panel.state.labels[c.RAM_LABELS_AREAS][0] = name


@pytest.fixture
def not_recent(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """The "checked recently" clock, moved by hand (well past setup)."""
    now = [1000.0]
    monkeypatch.setattr(config_check, "_monotonic", lambda: now[0])
    return now


# ------------------------------------------------------------------- pieces


def test_changed_blocks_only_counts_stored_blocks() -> None:
    stored = {name: "00" for name in BLOCKS}
    fresh = dict(stored) | {AREA_LABELS: "01", ZONE_LABELS: "01"}
    assert changed_blocks(stored, fresh) == [AREA_LABELS, ZONE_LABELS]
    # Not stored (an older entry), or not hex: not a change
    del stored[AREA_LABELS]
    stored[ZONE_LABELS] = "zz"
    assert changed_blocks(stored, fresh) == []


def test_change_words_in_order() -> None:
    assert change_words([GENERAL_OPTIONS, AREA_LABELS, ZONE_LABELS]) == [
        "names",
        "general_options",
    ]
    assert change_words([MODEL_STRING, SCENARIO_RECORDS]) == ["scenarios", "firmware"]
    assert change_words([]) == []


# ----------------------------------------------------------------- the check


async def test_unchanged_raises_nothing(
    hass: HomeAssistant, entry: ConfigEntry, not_recent: list[float]
) -> None:
    check = coordinator_of(hass, entry).config_check
    assert await check.async_check(CheckTrigger.WEEKLY) is CheckResult.SAME
    assert changed_issue(hass, entry) is None
    assert check.last is not None
    assert check.last["trigger"] == "weekly"
    assert check.last["result"] == "same"
    assert check.last["changed"] == []


async def test_changed_raises_the_issue(
    hass: HomeAssistant,
    entry: ConfigEntry,
    panel: FakePanel,
    not_recent: list[float],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A label and a scenario changed on the panel: one issue naming both."""
    name = panel.state.labels[c.RAM_LABELS_AREAS][0]
    record = panel.state.scenario_records[5]
    rename_area_1(panel)
    panel.state.scenario_records[5] = bytes.fromhex("1111111111000000")
    check = coordinator_of(hass, entry).config_check
    with caplog.at_level(logging.INFO):
        assert await check.async_check(CheckTrigger.WEEKLY) is CheckResult.CHANGED
    issue = changed_issue(hass, entry)
    assert issue is not None
    assert issue.translation_key == "configuration_changed"
    assert issue.translation_placeholders == {
        "title": "Test Panel",
        "changes": "names, scenarios",
    }
    assert issue.is_fixable
    assert issue.is_persistent
    assert check.last["changed"] == ["area_labels", "scenario_records"]
    # The log names the blocks, never a label
    assert "area_labels, scenario_records" in caplog.text
    assert "Renamed" not in caplog.text
    # Nothing was stored: the entry still has the old names
    assert area_names(entry.data[DATA_INITIAL_PANEL_CONFIG])[0] != "Renamed"

    # Undone on the panel: the next check clears it
    rename_area_1(panel, name)
    panel.state.scenario_records[5] = record
    not_recent[0] += RECENT
    assert await check.async_check(CheckTrigger.WEEKLY) is CheckResult.SAME
    assert changed_issue(hass, entry) is None


async def test_outputs_of_a_pin_that_matches_no_code_are_not_a_change(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel, not_recent: list[float]
) -> None:
    """While the PIN matches no user code its outputs read empty: Home
    Assistant asks for the PIN instead."""
    coordinator = coordinator_of(hass, entry)
    panel.state.pins[0] = "2468"
    assert await coordinator.panel.refresh_user_code() is False
    check = coordinator.config_check
    assert await check.async_check(CheckTrigger.WEEKLY) is CheckResult.SAME
    assert changed_issue(hass, entry) is None


async def test_user_code_change_raises_the_issue(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel, not_recent: list[float]
) -> None:
    """The user code's areas changed on the panel: the check looks the PIN up
    again and names the user code's permissions; the live code follows."""
    record = panel.state.code_records[0]
    panel.state.code_records[0] = (0x007F).to_bytes(2, "little") + record[2:]
    coordinator = coordinator_of(hass, entry)
    check = coordinator.config_check
    assert await check.async_check(CheckTrigger.WEEKLY) is CheckResult.CHANGED
    issue = changed_issue(hass, entry)
    assert issue is not None
    assert issue.translation_placeholders["changes"] == "the user code's permissions"
    assert check.last["changed"] == ["user_code_record"]
    assert coordinator.panel.user_areas == frozenset(range(1, 8))


async def test_pin_that_matches_no_code_asks_for_it(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel, not_recent: list[float]
) -> None:
    """The check finds the PIN matches no code: no repair, the PIN is asked."""
    panel.state.pins[0] = "2468"
    check = coordinator_of(hass, entry).config_check
    assert await check.async_check(CheckTrigger.WEEKLY) is CheckResult.SAME
    await hass.async_block_till_done()
    assert changed_issue(hass, entry) is None
    assert entry.async_get_active_flows(hass, {SOURCE_REAUTH})


async def test_changes_in_italian(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel, not_recent: list[float]
) -> None:
    hass.config.language = "it"
    rename_area_1(panel)
    await coordinator_of(hass, entry).config_check.async_check(CheckTrigger.WEEKLY)
    issue = changed_issue(hass, entry)
    assert issue is not None
    assert issue.translation_placeholders["changes"] == "nomi"


async def test_check_not_repeated_within_minutes(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel, not_recent: list[float]
) -> None:
    check = coordinator_of(hass, entry).config_check
    assert await check.async_check(CheckTrigger.WEEKLY) is CheckResult.SAME
    rename_area_1(panel)
    assert await check.async_check(CheckTrigger.OUTAGE_ENDED) is None
    not_recent[0] += RECENT
    assert await check.async_check(CheckTrigger.OUTAGE_ENDED) is CheckResult.CHANGED


@pytest.mark.parametrize(
    ("setup", "logged"),
    [
        ("refuse_connections", "not checked (weekly)"),
        ("in_programming", "in programming mode"),
    ],
)
async def test_check_that_fails_raises_nothing(
    hass: HomeAssistant,
    entry: ConfigEntry,
    panel: FakePanel,
    not_recent: list[float],
    caplog: pytest.LogCaptureFixture,
    setup: str,
    logged: str,
) -> None:
    """Unreachable or in programming mode: logged at info, no issue."""
    rename_area_1(panel)
    if setup == "in_programming":
        panel.state.in_programming = True
    check = coordinator_of(hass, entry).config_check
    with (
        caplog.at_level(logging.INFO),
        patch.object(
            SmartLivingPanel,
            "read_configuration",
            side_effect=TransportError("x"),
        )
        if setup == "refuse_connections"
        else contextlib.nullcontext(),
    ):
        assert await check.async_check(CheckTrigger.WEEKLY) is CheckResult.FAILED
    assert changed_issue(hass, entry) is None
    assert logged in caplog.text
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert check.last["result"] == "failed"


# ------------------------------------------------------------- the triggers


class CheckTimers:
    """The configuration check's timers, run by hand.

    Home Assistant's own time moving would also run the connection's
    timers early.
    """

    def __init__(self) -> None:
        self.delays: list[list] = []  # [seconds, job, cancelled]
        self.weekly: list[list] = []  # [interval, action, cancelled]

    def call_later(self, hass: HomeAssistant, delay: float, job: HassJob):
        timer = [delay, job, False]
        self.delays.append(timer)
        return lambda: timer.__setitem__(2, True)

    def track_time_interval(self, hass: HomeAssistant, action, interval, **_kwargs):
        timer = [interval, action, False]
        self.weekly.append(timer)
        return lambda: timer.__setitem__(2, True)

    def waiting(self) -> list[list]:
        return [t for t in self.delays if not t[2]]

    async def run_delay(self, hass: HomeAssistant) -> None:
        """The delay waiting ends."""
        (timer,) = self.waiting()
        assert timer[0] == CHECK_DELAY
        timer[2] = True
        timer[1].target(dt_util.utcnow())
        await hass.async_block_till_done(wait_background_tasks=True)

    async def run_weekly(self, hass: HomeAssistant) -> None:
        for timer in self.weekly:
            if not timer[2]:
                assert timer[0] == CHECK_INTERVAL
                timer[1](dt_util.utcnow())
        await hass.async_block_till_done(wait_background_tasks=True)


@pytest.fixture
def timers(monkeypatch: pytest.MonkeyPatch) -> CheckTimers:
    fake = CheckTimers()
    monkeypatch.setattr(config_check, "async_call_later", fake.call_later)
    monkeypatch.setattr(
        config_check, "async_track_time_interval", fake.track_time_interval
    )
    return fake


@pytest.mark.configuration_check
async def test_checked_when_the_integration_starts(
    hass: HomeAssistant, panel: FakePanel, timers: CheckTimers, not_recent: list[float]
) -> None:
    """Once after setup, after the delay; then every week."""
    entry = await add_entry(hass, panel)
    check = coordinator_of(hass, entry).config_check
    assert check.last is None
    await timers.run_delay(hass)
    assert check.last is not None
    assert check.last["trigger"] == "setup"
    assert check.last["result"] == "same"

    rename_area_1(panel)
    not_recent[0] += RECENT
    await timers.run_weekly(hass)
    await timers.run_delay(hass)
    assert check.last["trigger"] == "weekly"
    assert changed_issue(hass, entry) is not None
    await hass.config_entries.async_unload(entry.entry_id)
    assert not timers.waiting()
    assert all(timer[2] for timer in timers.weekly)


@pytest.mark.configuration_check
async def test_not_checked_at_a_start_that_stored_it(
    hass: HomeAssistant, panel: FakePanel, timers: CheckTimers, not_recent: list[float]
) -> None:
    """A reload right after the configuration was stored checks nothing."""
    entry = await add_entry(hass, panel)
    coordinator = coordinator_of(hass, entry)
    await timers.run_delay(hass)
    assert coordinator.config_check.last is not None
    not_recent[0] += RECENT

    await reread(hass, entry.entry_id)
    check = coordinator_of(hass, entry).config_check
    assert check is not coordinator.config_check  # reloaded
    await timers.run_delay(hass)
    assert check.last is None
    await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.configuration_check
async def test_no_scheduled_check_with_polling_turned_off(
    hass: HomeAssistant, panel: FakePanel, timers: CheckTimers, not_recent: list[float]
) -> None:
    entry = await add_entry(hass, panel)
    await timers.run_delay(hass)
    hass.config_entries.async_update_entry(entry, pref_disable_polling=True)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert not timers.waiting()
    assert all(timer[2] for timer in timers.weekly)
    await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.configuration_check
async def test_checked_after_programming_mode_ends(
    hass: HomeAssistant,
    timers: CheckTimers,
    entry: ConfigEntry,
    panel: FakePanel,
    not_recent: list[float],
) -> None:
    """The programming flag goes off: one check after the delay; a new
    trigger meanwhile starts the delay again."""
    await timers.run_delay(hass)  # the setup check
    not_recent[0] += RECENT
    check = coordinator_of(hass, entry).config_check
    panel.state.in_programming = True
    await refresh(hass, entry)
    assert not timers.waiting()  # no check while programming
    rename_area_1(panel)
    panel.state.in_programming = False
    await refresh(hass, entry)
    assert len(timers.waiting()) == 1
    log(panel, PROGRAMMING_MODE, on=False)
    await refresh(hass, entry)
    assert len(timers.waiting()) == 1  # the same check, later
    await timers.run_delay(hass)
    assert check.last["trigger"] == "programming_ended"
    assert changed_issue(hass, entry) is not None


@pytest.mark.configuration_check
async def test_checked_after_the_programming_mode_event(
    hass: HomeAssistant,
    timers: CheckTimers,
    entry: ConfigEntry,
    panel: FakePanel,
    not_recent: list[float],
) -> None:
    """A programming session too short for the flag to be seen: its end in
    the event log starts the check; its start does not."""
    await timers.run_delay(hass)
    not_recent[0] += RECENT
    rename_area_1(panel)
    log(panel, PROGRAMMING_MODE, on=True)
    await refresh(hass, entry)
    assert not timers.waiting()
    log(panel, PROGRAMMING_MODE, on=False)
    await refresh(hass, entry)
    await timers.run_delay(hass)
    check = coordinator_of(hass, entry).config_check
    assert check.last["trigger"] == "programming_ended"
    assert changed_issue(hass, entry) is not None


@pytest.mark.configuration_check
async def test_waits_for_the_panel_to_answer(
    hass: HomeAssistant,
    timers: CheckTimers,
    entry: ConfigEntry,
    panel: FakePanel,
    not_recent: list[float],
) -> None:
    """At the end of the delay the panel is not answering: the check waits
    another delay."""
    coordinator = coordinator_of(hass, entry)
    coordinator.last_update_success = False
    await timers.run_delay(hass)
    assert coordinator.config_check.last is None
    coordinator.last_update_success = True
    await timers.run_delay(hass)
    assert coordinator.config_check.last["trigger"] == "setup"


@pytest.mark.scheduled_polling
@pytest.mark.configuration_check
async def test_checked_after_a_long_outage(
    hass: HomeAssistant,
    panel: FakePanel,
    clock: FakeTime,  # noqa: F811
    timers: CheckTimers,
    not_recent: list[float],
) -> None:
    entry = await add_entry(hass, panel)
    await timers.run_delay(hass)  # the setup check
    not_recent[0] += RECENT
    await advance(hass, clock, 1)
    with patch.object(SmartLivingPanel, "read_zones", side_effect=TransportError("x")):
        for _ in range(30):
            await advance(hass, clock, 1)
    assert not timers.waiting()
    for _ in range(5):
        await advance(hass, clock, 1)
    await timers.run_delay(hass)
    assert coordinator_of(hass, entry).config_check.last["trigger"] == "outage_ended"
    await hass.config_entries.async_unload(entry.entry_id)


# ------------------------------------------------- the issue and its fix


async def start_fix(hass: HomeAssistant, issue_id: str) -> dict[str, Any]:
    """Open an issue's fix flow, as the Repairs page does."""
    assert await async_setup_component(hass, "repairs", {})
    manager = hass.data["repairs"]["flow_manager"]
    return await manager.async_init(DOMAIN, data={"issue_id": issue_id})


async def submit_fix(hass: HomeAssistant, flow_id: str) -> dict[str, Any]:
    return await hass.data["repairs"]["flow_manager"].async_configure(flow_id, {})


async def raise_changed(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel
) -> ir.IssueEntry:
    rename_area_1(panel)
    await coordinator_of(hass, entry).config_check.async_check(CheckTrigger.WEEKLY)
    issue = changed_issue(hass, entry)
    assert issue is not None
    return issue


@pytest.mark.real_http  # the repairs integration needs the HTTP server
async def test_fix_reads_stores_and_reloads(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel, not_recent: list[float]
) -> None:
    issue = await raise_changed(hass, entry, panel)
    result = await start_fix(hass, issue.issue_id)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "confirm"
    # The issue's own text is shown by this step, with what changed
    assert result["description_placeholders"] == {
        "title": "Test Panel",
        "changes": "names",
    }
    old = coordinator_of(hass, entry)
    writes = len(panel.programming_writes) + len(panel.no_programming_writes)

    result = await submit_fix(hass, result["flow_id"])
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert changed_issue(hass, entry) is None
    assert area_names(entry.data[DATA_INITIAL_PANEL_CONFIG])[0] == "Renamed"
    assert entry.state is ConfigEntryState.LOADED
    assert coordinator_of(hass, entry) is not old  # reloaded
    # Reads only
    assert len(panel.programming_writes) + len(panel.no_programming_writes) == writes


async def test_issue_survives_a_reload_until_stored(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel, not_recent: list[float]
) -> None:
    await raise_changed(hass, entry, panel)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert changed_issue(hass, entry) is not None
    # Cleared by the Re-read panel configuration action
    await reread(hass, entry.entry_id)
    assert changed_issue(hass, entry) is None


async def test_issue_cleared_by_the_button(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel, not_recent: list[float]
) -> None:
    await raise_changed(hass, entry, panel)
    button = registry_entry(hass, entry, "button", "_reread_panel_configuration")
    await hass.services.async_call(
        "button", "press", {"entity_id": button.entity_id}, blocking=True
    )
    await hass.async_block_till_done()
    assert changed_issue(hass, entry) is None


@pytest.mark.real_http  # the repairs integration needs the HTTP server
async def test_fix_in_programming_mode(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel, not_recent: list[float]
) -> None:
    issue = await raise_changed(hass, entry, panel)
    result = await start_fix(hass, issue.issue_id)
    panel.state.in_programming = True
    result = await submit_fix(hass, result["flow_id"])
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "panel_programming"}
    assert changed_issue(hass, entry) is not None


@pytest.mark.real_http  # the repairs integration needs the HTTP server
async def test_fix_with_the_panel_away(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel, not_recent: list[float]
) -> None:
    issue = await raise_changed(hass, entry, panel)
    result = await start_fix(hass, issue.issue_id)
    with patch.object(
        SmartLivingPanel, "read_configuration", side_effect=TransportError("x")
    ):
        result = await submit_fix(hass, result["flow_id"])
    assert result["errors"] == {"base": "cannot_connect"}


@pytest.mark.real_http  # the repairs integration needs the HTTP server
async def test_fix_of_an_entry_not_loaded(
    hass: HomeAssistant, panel: FakePanel, not_recent: list[float]
) -> None:
    entry = await add_entry(hass, panel)
    issue = await raise_changed(hass, entry, panel)
    assert await hass.config_entries.async_unload(entry.entry_id)
    result = await start_fix(hass, issue.issue_id)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "entry_not_loaded"
    assert changed_issue(hass, entry) is not None


async def test_reconfigure_clears_the_issue(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel, not_recent: list[float]
) -> None:
    await raise_changed(hass, entry, panel)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"host": panel.host, "port": panel.port}
    )
    await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"
    assert changed_issue(hass, entry) is None
