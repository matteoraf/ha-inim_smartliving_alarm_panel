"""Reauthentication: a PIN the panel no longer accepts, SmartLAN/G
credentials that changed."""

from collections.abc import AsyncGenerator
import logging
from typing import Any

from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import issue_registry as ir
import pytest

from custom_components.inim_smartliving_alarm import coordinator as coordinator_module
from custom_components.inim_smartliving_alarm.const import (
    DATA_COORDINATOR,
    DATA_INITIAL_PANEL_CONFIG,
    DOMAIN,
)
from custom_components.inim_smartliving_alarm.coordinator import (
    PIN_RECHECK_INTERVAL,
    UNDECRYPTABLE_READS,
)
from custom_components.inim_smartliving_alarm.stored_config import area_names

from .conftest import shows
from .fake_panel import FakePanel, const as c
from .fake_panel.server import TRANSPORT_G
from .test_config_flow import (
    OPTIONS,
    PASSWORD,
    USERNAME,
    board_form,
    pick_items,
    submit,
)
from .test_init_baseline import SCENARIO_3_BUTTON, call
from .test_panel_events import refresh

pytestmark = pytest.mark.usefixtures("socket_enabled")


@pytest.fixture
def now(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """The coordinator's clock, moved by hand."""
    clock = [1000.0]
    monkeypatch.setattr(coordinator_module, "_now", lambda: clock[0])
    return clock


def reauth_flows(hass: HomeAssistant, entry: ConfigEntry) -> list[dict[str, Any]]:
    return [
        flow
        for flow in hass.config_entries.flow.async_progress_by_handler(DOMAIN)
        if flow["context"].get("source") == SOURCE_REAUTH
        and flow["context"].get("entry_id") == entry.entry_id
    ]


def reauth_issue(hass: HomeAssistant, entry: ConfigEntry) -> ir.IssueEntry | None:
    return ir.async_get(hass).async_get_issue(
        "homeassistant", f"config_entry_reauth_{DOMAIN}_{entry.entry_id}"
    )


async def reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()


async def press_refused(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """A command the panel refuses for the PIN (followed by a read)."""
    with pytest.raises(HomeAssistantError) as err:
        await call(hass, entry, "button", "press", SCENARIO_3_BUTTON)
    assert err.value.translation_key == "refused_invalid_code"
    await hass.async_block_till_done()


# ------------------------------------------------------------------ the PIN


async def test_pin_matching_no_code_at_setup(
    hass: HomeAssistant,
    now: list[float],
    entry: ConfigEntry,
    panel: FakePanel,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The entry loads and reads; Home Assistant asks for the PIN."""
    panel.state.pins[0] = "2468"  # the code's PIN changed on the panel
    with caplog.at_level(logging.DEBUG):
        await reload(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    (flow,) = reauth_flows(hass, entry)
    assert flow["step_id"] == "reauth_pin"
    assert reauth_issue(hass, entry) is not None
    assert not shows("1234", caplog.text)

    # A PIN of no user code is refused in the form
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"pin": "9999"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_pin"}

    # The new one is stored with the configuration, and the entry reloads
    panel.state.labels[c.RAM_LABELS_AREAS][0] = "Read again"
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"pin": "2468"}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data["pin"] == "2468"
    assert area_names(entry.data[DATA_INITIAL_PANEL_CONFIG])[0] == "Read again"
    assert entry.state is ConfigEntryState.LOADED
    assert hass.data[DOMAIN][entry.entry_id][DATA_COORDINATOR].panel.user_code_found
    assert reauth_issue(hass, entry) is None
    assert not reauth_flows(hass, entry)


async def test_pin_changed_while_running(
    hass: HomeAssistant,
    now: list[float],
    entry: ConfigEntry,
    panel: FakePanel,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A refused command has the PIN looked up again, at most once a
    minute; a PIN of no code starts one request."""
    coordinator = hass.data[DOMAIN][entry.entry_id][DATA_COORDINATOR]
    panel.state.pins[0] = "2468"
    reads = len(panel.requests)
    await press_refused(hass, entry)
    # Within a minute of setup: not looked up yet
    assert not reauth_flows(hass, entry)
    assert coordinator.pin_check_reason == "setup"

    now[0] += PIN_RECHECK_INTERVAL
    with caplog.at_level(logging.DEBUG):
        await refresh(hass, entry)
    (flow,) = reauth_flows(hass, entry)
    assert flow["step_id"] == "reauth_pin"
    assert coordinator.pin_check_reason == "refused_command"
    assert not coordinator.panel.user_code_found
    assert "no longer matches any user code" in caplog.text
    assert not shows("1234", caplog.text)
    assert len(panel.requests) > reads

    # Another refusal within the minute: no new lookup, no second request
    await press_refused(hass, entry)
    checked = coordinator.pin_checked
    await refresh(hass, entry)
    assert coordinator.pin_checked == checked
    now[0] += PIN_RECHECK_INTERVAL
    await refresh(hass, entry)
    assert coordinator.pin_checked != checked
    assert len(reauth_flows(hass, entry)) == 1
    assert coordinator.panel.pin_refusals == 2

    # No refused command since: the PIN is not looked up again
    checked = coordinator.pin_checked
    now[0] += PIN_RECHECK_INTERVAL
    await refresh(hass, entry)
    assert coordinator.pin_checked == checked


async def test_refused_pin_still_in_the_table(
    hass: HomeAssistant,
    now: list[float],
    entry: ConfigEntry,
    panel: FakePanel,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Refused, but the PIN still matches its code: a warning, no request."""
    monkeypatch.setattr(type(panel.state), "execute_scenario", lambda self, payload: 1)
    now[0] += PIN_RECHECK_INTERVAL
    with caplog.at_level(logging.WARNING):
        await press_refused(hass, entry)
        await refresh(hass, entry)
    assert "still matches user code 1" in caplog.text
    assert not reauth_flows(hass, entry)
    coordinator = hass.data[DOMAIN][entry.entry_id][DATA_COORDINATOR]
    assert not coordinator.panel.pin_refused


async def test_accepted_command_clears_the_refusal(
    hass: HomeAssistant, now: list[float], entry: ConfigEntry, panel: FakePanel
) -> None:
    coordinator = hass.data[DOMAIN][entry.entry_id][DATA_COORDINATOR]
    panel.state.pins[0] = "2468"
    await press_refused(hass, entry)
    assert coordinator.panel.pin_refused
    panel.state.pins[0] = "1234"
    await call(hass, entry, "button", "press", SCENARIO_3_BUTTON)
    assert not coordinator.panel.pin_refused


# ------------------------------------------------------------- SmartLAN/G


@pytest.fixture
async def g_panel(socket_enabled: None) -> AsyncGenerator[FakePanel]:
    fake = FakePanel(transport=TRANSPORT_G, username=USERNAME, password=PASSWORD)
    await fake.start()
    yield fake
    await fake.stop()


async def add_g_entry(hass: HomeAssistant, g_panel: FakePanel) -> ConfigEntry:
    flow_id = await board_form(hass, "smartlan_g")
    result = await submit(
        hass,
        flow_id,
        {
            "host": g_panel.host,
            "port": g_panel.port,
            "username": USERNAME,
            "password": PASSWORD,
            "pin": "1234",
            "panel_name": "Panel G",
        },
    )
    await pick_items(hass, flow_id, result)
    result = await submit(hass, flow_id, OPTIONS)
    await hass.async_block_till_done()
    return result["result"]


async def test_board_credentials_refused_at_setup(
    hass: HomeAssistant, g_panel: FakePanel, caplog: pytest.LogCaptureFixture
) -> None:
    """Replies that do not decrypt at setup: Home Assistant asks for the
    board's user name and password; the new ones load the entry."""
    entry = await add_g_entry(hass, g_panel)
    g_panel.reply_with_credentials("admin", "new-secret")
    with caplog.at_level(logging.DEBUG):
        await reload(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert "did not accept the user name and password" in (entry.reason or "")
    (flow,) = reauth_flows(hass, entry)
    assert flow["step_id"] == "reauth_board"
    assert PASSWORD not in caplog.text

    # Still the old ones: refused in the form
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"username": USERNAME, "password": PASSWORD}
    )
    assert result["errors"] == {"base": "invalid_auth"}

    g_panel.set_credentials("admin", "new-secret")
    g_panel_requests = len(g_panel.requests)
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"username": "admin", "password": "new-secret"}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data["username"] == "admin"
    assert entry.data["password"] == "new-secret"
    assert entry.data["pin"] == "1234"  # left empty: kept
    assert entry.state is ConfigEntryState.LOADED
    assert len(g_panel.requests) > g_panel_requests
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_board_credentials_changed_while_running(
    hass: HomeAssistant, g_panel: FakePanel
) -> None:
    """One reply that does not decrypt is not enough; UNDECRYPTABLE_READS
    in a row ask once; the entry keeps reading."""
    entry = await add_g_entry(hass, g_panel)
    g_panel.reply_with_credentials("admin", "new-secret")
    for _ in range(UNDECRYPTABLE_READS - 1):
        await refresh(hass, entry)
    assert not reauth_flows(hass, entry)
    await refresh(hass, entry)
    (flow,) = reauth_flows(hass, entry)
    assert flow["step_id"] == "reauth_board"
    await refresh(hass, entry)
    assert len(reauth_flows(hass, entry)) == 1
    assert entry.state is ConfigEntryState.LOADED

    # The board back on the old ones: reads go through again
    g_panel.reply_with_credentials(USERNAME, PASSWORD)
    await refresh(hass, entry)
    coordinator = hass.data[DOMAIN][entry.entry_id][DATA_COORDINATOR]
    assert coordinator.last_update_success
    hass.config_entries.flow.async_abort(flow["flow_id"])
    assert await hass.config_entries.async_unload(entry.entry_id)
