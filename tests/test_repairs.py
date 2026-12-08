"""The repair issues: leftover entities and their fix, what goes with the
entry, the texts of every issue."""

import json
from pathlib import Path

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er, issue_registry as ir
import pytest

from custom_components.inim_smartliving_alarm import issues
from custom_components.inim_smartliving_alarm.const import DOMAIN

from .conftest import add_entry
from .fake_panel import FakePanel
from .test_configuration_check import start_fix, submit_fix

# The repairs integration needs the HTTP server
pytestmark = [pytest.mark.usefixtures("socket_enabled"), pytest.mark.real_http]

COMPONENT = (
    Path(__file__).parent.parent / "custom_components" / "inim_smartliving_alarm"
)


def leftover_issue(hass: HomeAssistant, entry: ConfigEntry) -> ir.IssueEntry | None:
    return ir.async_get(hass).async_get_issue(
        DOMAIN, f"leftover_entities_{entry.entry_id}"
    )


def make_leftovers(hass: HomeAssistant, entry: ConfigEntry) -> list[str]:
    """Entities an older version made for terminals that are not zones."""
    registry = er.async_get(hass)
    return [
        registry.async_get_or_create(
            platform,
            DOMAIN,
            f"{entry.entry_id}{suffix}",
            config_entry=entry,
            suggested_object_id=f"test_panel{suffix}",
        ).entity_id
        for platform, suffix in (
            ("binary_sensor", "_zone_38"),
            ("binary_sensor", "_zone_tamper_38"),
            ("switch", "_zone_enabled_switch_40"),
        )
    ]


async def reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()


async def test_no_leftovers_no_issue(hass: HomeAssistant, entry: ConfigEntry) -> None:
    assert leftover_issue(hass, entry) is None


async def test_leftover_entities_issue_and_fix(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel
) -> None:
    """Counted in the issue; listed by the fix, which removes them only."""
    leftovers = make_leftovers(hass, entry)
    await reload(hass, entry)
    issue = leftover_issue(hass, entry)
    assert issue is not None
    assert issue.translation_key == "leftover_entities"
    assert issue.translation_placeholders == {"title": "Test Panel", "count": "3"}
    assert issue.is_fixable
    assert not issue.is_persistent
    registry = er.async_get(hass)
    others = len(er.async_entries_for_config_entry(registry, entry.entry_id)) - 3
    requests = len(panel.requests)

    result = await start_fix(hass, issue.issue_id)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "confirm"
    assert result["description_placeholders"] == {
        "title": "Test Panel",
        "count": "3",
        "entities": ", ".join(sorted(leftovers)),
    }
    result = await submit_fix(hass, result["flow_id"])
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert leftover_issue(hass, entry) is None
    for entity_id in leftovers:
        assert registry.async_get(entity_id) is None
    assert len(er.async_entries_for_config_entry(registry, entry.entry_id)) == others
    assert len(panel.requests) == requests  # nothing sent to the panel

    await reload(hass, entry)
    assert leftover_issue(hass, entry) is None


async def test_leftovers_removed_meanwhile(
    hass: HomeAssistant, entry: ConfigEntry
) -> None:
    """Deleted by hand before the fix runs: the fix has nothing left to do."""
    leftovers = make_leftovers(hass, entry)
    await reload(hass, entry)
    issue = leftover_issue(hass, entry)
    assert issue is not None
    registry = er.async_get(hass)
    for entity_id in leftovers:
        registry.async_remove(entity_id)
    result = await start_fix(hass, issue.issue_id)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "nothing_left"


async def test_every_issue_goes_with_the_entry(
    hass: HomeAssistant, panel: FakePanel
) -> None:
    entry = await add_entry(hass, panel)
    issues.async_report_configuration_changed(hass, entry, "names")
    issues.async_report_panel_clock(hass, entry, behind=True, offset="12 min")
    issues.async_report_leftover_entities(hass, entry, 2)
    assert len(issues.active_issues(hass, entry.entry_id)) == 3
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    registry = ir.async_get(hass)
    for key in issues.ISSUES:
        assert registry.async_get_issue(DOMAIN, f"{key}_{entry.entry_id}") is None


async def test_active_issues_for_a_report(
    hass: HomeAssistant, entry: ConfigEntry
) -> None:
    issues.async_report_panel_clock(hass, entry, behind=False, offset="1 h 03 min")
    (found,) = issues.active_issues(hass, entry.entry_id)
    assert found["issue"] == "panel_clock"
    assert found["text"] == "panel_clock_ahead"
    assert found["created"]
    # Nothing that names the panel or its place
    assert "Test Panel" not in json.dumps(found)


@pytest.mark.parametrize(
    "name", ["strings.json", "translations/en.json", "translations/it.json"]
)
def test_every_issue_has_its_texts(name: str) -> None:
    """Title and description of each issue; the fix flows' steps."""
    texts = json.loads((COMPONENT / name).read_text(encoding="utf-8"))["issues"]
    keys = {
        "unsupported_panel",
        "configuration_changed",
        "panel_clock_behind",
        "panel_clock_ahead",
        "leftover_entities",
        "zones_still_bypassed",
        "restricted_user_removed",
    }
    assert set(texts) == keys
    fixable = {"configuration_changed", "leftover_entities"}
    for key in keys:
        assert texts[key]["title"].startswith("{title}")
    for key in keys - fixable:
        assert texts[key]["description"]
    for key in fixable:
        # A fixable issue's text is its fix flow's first step (hassfest
        # refuses a description next to a fix flow)
        assert "description" not in texts[key]
        assert texts[key]["fix_flow"]["step"]["confirm"]["description"]


async def test_scenario_buttons_and_outputs_the_code_may_not_use_are_leftovers(
    hass: HomeAssistant, panel: FakePanel
) -> None:
    """With code 2 (areas 1-7): the button of a scenario that arms area 9
    only, and an output the code may not switch, are listed and removed."""
    panel.state.scenario_records[4] = bytes([0, 0, 0, 0, 0x01]) + bytes(
        len(panel.state.scenario_records[4]) - 5
    )  # scenario 5 arms area 9 only
    entry = await add_entry(hass, panel, pin="4321")
    registry = er.async_get(hass)
    leftovers = [
        registry.async_get_or_create(
            platform,
            DOMAIN,
            f"{entry.entry_id}{suffix}",
            config_entry=entry,
            suggested_object_id=f"test_panel{suffix}",
        ).entity_id
        for platform, suffix in (
            ("button", "_scenario_button_4"),
            ("switch", "_terminal_output_5"),
        )
    ]
    await reload(hass, entry)
    issue = leftover_issue(hass, entry)
    assert issue is not None
    assert issue.translation_placeholders["count"] == "2"
    result = await start_fix(hass, issue.issue_id)
    assert result["description_placeholders"]["entities"] == ", ".join(
        sorted(leftovers)
    )
    await submit_fix(hass, result["flow_id"])
    for entity_id in leftovers:
        assert registry.async_get(entity_id) is None
    # The scenario's sensor stays
    assert registry.async_get_entity_id(
        "binary_sensor", DOMAIN, f"{entry.entry_id}_scenario_4_active_bs"
    )
    assert await hass.config_entries.async_unload(entry.entry_id)
