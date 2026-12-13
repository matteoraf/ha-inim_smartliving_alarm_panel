"""Restricted users: the code Home Assistant asks of them, checked in Home
Assistant and never sent to the panel; everyone else as before."""

import asyncio
import json
import logging
import re
from typing import Any

from homeassistant.auth.models import User
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Context, HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import issue_registry as ir
import pytest
from pytest_homeassistant_custom_component.common import (
    CLIENT_ID,
    async_capture_events,
)
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.inim_smartliving_alarm import ha_code
from custom_components.inim_smartliving_alarm.const import (
    CONF_CODE_HASH,
    DATA_INITIAL_PANEL_CONFIG,
    DOMAIN,
    EVENT_WRONG_CODE,
)
from custom_components.inim_smartliving_alarm.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.inim_smartliving_alarm.ha_code import (
    Guard,
    WrongCodes,
    code_format,
    code_length_error,
    code_matches,
    guards_for_modes,
    guards_for_scenario,
    hash_code,
)
from custom_components.inim_smartliving_alarm.protocol.commands import ArmMode
from custom_components.inim_smartliving_alarm.stored_config import stored_zone

from .fake_panel import FakePanel, const as c
from .test_config_flow import open_options, unload_all
from .test_init_baseline import (
    ALARM_PANEL,
    AREA_3_SWITCH,
    entity_id_for,
    refresh,
)
from .test_outputs import entity_of, import_outputs, outputs_panel  # noqa: F401

pytestmark = pytest.mark.usefixtures("socket_enabled")

CODE = "4826"  # not the PIN (1234)
AREA_3_SELECT = ("select", "_area_mode_select_3")
ZONE_36_SWITCH = ("switch", "_zone_enabled_switch_36")
AWAY_BUTTON = ("button", "_scenario_button_0")  # arms every area
DISARM_BUTTON = ("button", "_scenario_button_1")  # disarms every area
STOP_SIRENS = ("button", "_stop_sirens")
CLEAR_CALLS = ("button", "_clear_call_queue")
COMMAND = f"{DOMAIN}/command"


@pytest.fixture(autouse=True)
def quick_hash(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fewer hash rounds: the tests hash and check many codes."""
    monkeypatch.setattr(ha_code, "CODE_HASH_ITERATIONS", 1000)


@pytest.fixture
async def tablet(hass: HomeAssistant, hass_owner_user: User) -> User:
    """The user a wall tablet is logged in as: a user, not an admin (the
    owner exists first: the first user would be the owner)."""
    return await hass.auth.async_create_user("Tablet", group_ids=["system-users"])


@pytest.fixture
async def tablet_token(hass: HomeAssistant, tablet: User) -> str:
    """An access token of the tablet's user, for the websocket."""
    refresh = await hass.auth.async_create_refresh_token(tablet, CLIENT_ID)
    return hass.auth.async_create_access_token(refresh)


async def restrict(
    hass: HomeAssistant,
    entry: ConfigEntry,
    users: list[str],
    *,
    choice: str = "disarm",
    code: str | None = CODE,
    repeat: str | None = None,
) -> dict:
    """Save the Restricted users options; the result of the form."""
    result = await open_options(hass, entry, "restricted")
    data: dict[str, Any] = {"code_required": choice, "restricted_users": users}
    if code is not None:
        data["new_code"] = code
        data["new_code_repeat"] = code if repeat is None else repeat
    result = await hass.config_entries.options.async_configure(result["flow_id"], data)
    await hass.async_block_till_done()
    return result


def shows(code: str, text: str) -> bool:
    """Whether a text holds a code as a value of its own: not inside a
    longer number or a hex string (a salt, a hash, a timestamp)."""
    return re.search(rf"(?<![0-9a-f]){code}(?![0-9a-f])", text) is not None


def writes(panel: FakePanel) -> list[Any]:
    """The writes the fake panel received (commands)."""
    return [request for request in panel.requests if request.write]


async def act(
    hass: HomeAssistant,
    entry: ConfigEntry,
    entity: tuple[str, str],
    service: str,
    user: User | None,
    **data: Any,
) -> None:
    """Call an entity's action as a user (None: no user, as automations)."""
    await hass.services.async_call(
        entity[0],
        service,
        {"entity_id": entity_id_for(hass, entry, entity), **data},
        blocking=True,
        context=Context(user_id=None if user is None else user.id),
    )


async def refused(
    hass: HomeAssistant,
    entry: ConfigEntry,
    entity: tuple[str, str],
    service: str,
    user: User | None,
    panel: FakePanel,
    key: str,
    **data: Any,
) -> None:
    """The action is refused with this key, and nothing is sent."""
    sent = len(writes(panel))
    with pytest.raises(ServiceValidationError) as err:
        await act(hass, entry, entity, service, user, **data)
    assert err.value.translation_key == key
    assert len(writes(panel)) == sent


# ------------------------------------------------------------------ the code


def test_codes_are_hashed_with_a_salt() -> None:
    """A salted hash per code; the code itself is never stored."""
    first, second = hash_code(CODE), hash_code(CODE)
    assert first["salt"] != second["salt"] and first["hash"] != second["hash"]
    assert not shows(CODE, json.dumps(first))
    assert code_matches(first, CODE) and code_matches(second, CODE)
    assert not code_matches(first, "4827")
    assert not code_matches(None, CODE)
    assert not code_matches({"salt": "zz"}, CODE)
    assert first["format"] == "number"
    assert hash_code("tablet").get("format") == "text"
    assert code_format("１２３４") == "text"  # digits, not ASCII


def test_code_lengths() -> None:
    assert code_length_error("123") == "code_too_short"
    assert code_length_error("1234") is None
    assert code_length_error("x" * 16) is None
    assert code_length_error("x" * 17) == "code_too_long"


def test_what_modes_and_scenarios_do() -> None:
    assert guards_for_modes([ArmMode.DISARM]) == {Guard.DISARM}
    assert guards_for_modes([ArmMode.AWAY, ArmMode.KEEP]) == {Guard.ARM}
    assert guards_for_modes([ArmMode.STAY, ArmMode.DISARM]) == {
        Guard.ARM,
        Guard.DISARM,
    }
    assert guards_for_modes([ArmMode.KEEP]) == set()
    # Without the stored scenario records, a scenario may do anything
    assert guards_for_scenario({}, 1) == {Guard.DISARM, Guard.ARM, Guard.OUTPUT}


def test_wrong_codes_per_user() -> None:
    """The 5th wrong code in a row starts a wait; each after it another; a
    right code starts again. Users are counted apart."""
    codes = WrongCodes()
    assert [codes.add("tablet", 0) for _ in range(5)] == [False] * 4 + [True]
    assert codes.waiting("tablet", 1) == 59
    assert codes.waiting("kitchen", 1) == 0
    assert codes.waiting("tablet", 60) == 0
    assert codes.add("tablet", 61) is True  # still 5 in a row
    codes.reset("tablet")
    assert codes.add("tablet", 200) is False
    assert codes.waiting("tablet", 200) == 0


# ---------------------------------------------------------------- the options


async def test_options_step(
    hass: HomeAssistant, entry: ConfigEntry, tablet: User, hass_admin_user: User
) -> None:
    """Non-admin, non-system, active users offered; errors; saved as a hash
    with the options in one update."""
    result = await open_options(hass, entry, "restricted")
    assert result["type"] is FlowResultType.FORM
    schema = {str(key): value for key, value in result["data_schema"].schema.items()}
    offered = {
        option["value"] for option in schema["restricted_users"].config["options"]
    }
    assert tablet.id in offered
    assert hass_admin_user.id not in offered
    assert all(
        not user.system_generated
        for user in await hass.auth.async_get_users()
        if user.id in offered
    )

    for data, errors in (
        ({"restricted_users": [tablet.id]}, {"new_code": "code_missing"}),
        (
            {"restricted_users": [], "new_code": CODE, "new_code_repeat": CODE},
            {"restricted_users": "no_restricted_users"},
        ),
        (
            {
                "restricted_users": [tablet.id],
                "new_code": CODE,
                "new_code_repeat": "4827",
            },
            {"new_code_repeat": "code_mismatch"},
        ),
        (
            {
                "restricted_users": [tablet.id],
                "new_code": "123",
                "new_code_repeat": "123",
            },
            {"new_code": "code_too_short"},
        ),
        (
            {
                "restricted_users": [tablet.id],
                "new_code": "1" * 17,
                "new_code_repeat": "1" * 17,
            },
            {"new_code": "code_too_long"},
        ),
    ):
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"code_required": "disarm", **data}
        )
        assert result["type"] is FlowResultType.FORM
        assert result["errors"] == errors, data

    # A user that is not offered (an admin) can't be picked
    with pytest.raises(InvalidData):
        await hass.config_entries.options.async_configure(
            result["flow_id"],
            {
                "code_required": "disarm",
                "restricted_users": [hass_admin_user.id],
                "new_code": CODE,
                "new_code_repeat": CODE,
            },
        )

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "code_required": "arm_disarm",
            "restricted_users": [tablet.id],
            "new_code": CODE,
            "new_code_repeat": CODE,
        },
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["code_required"] == "arm_disarm"
    assert entry.options["restricted_users"] == [tablet.id]
    stored = entry.data[CONF_CODE_HASH]
    assert code_matches(stored, CODE)
    assert not shows(CODE, json.dumps({**entry.data, **entry.options}))
    assert "new_code" not in entry.options

    # The choice changed, the code kept (empty fields)
    await restrict(hass, entry, [tablet.id], choice="disarm", code=None)
    assert entry.options["code_required"] == "disarm"
    assert entry.data[CONF_CODE_HASH] == stored

    # Off: the code goes, the users stay for next time
    await restrict(hass, entry, [tablet.id], choice="off", code=None)
    assert CONF_CODE_HASH not in entry.data
    assert entry.options["restricted_users"] == [tablet.id]
    result = await open_options(hass, entry, "restricted")
    schema = {key: key for key in result["data_schema"].schema}
    field = next(key for key in schema if str(key) == "restricted_users")
    assert field.default() == [tablet.id]


async def test_a_removed_user_raises_a_repair_issue(
    hass: HomeAssistant, entry: ConfigEntry, tablet: User
) -> None:
    """A listed user removed: a repair issue; saving the options drops the
    user and clears it."""
    kitchen = await hass.auth.async_create_user("Kitchen", group_ids=["system-users"])
    await restrict(hass, entry, [tablet.id, kitchen.id])
    issue_id = f"restricted_user_removed_{entry.entry_id}"
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None

    await hass.auth.async_remove_user(kitchen)
    await hass.async_block_till_done()
    issue = ir.async_get(hass).async_get_issue(DOMAIN, issue_id)
    assert issue is not None
    assert issue.translation_placeholders == {"title": entry.title, "count": "1"}

    # The form lists only the users that exist: saving drops the removed one
    result = await open_options(hass, entry, "restricted")
    field = next(
        key for key in result["data_schema"].schema if str(key) == "restricted_users"
    )
    assert field.default() == [tablet.id]
    await restrict(hass, entry, [tablet.id], code=None)
    assert entry.options["restricted_users"] == [tablet.id]
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None


# ------------------------------------------------------- what refuses, for whom


async def test_entities_refuse_restricted_users_only(
    hass: HomeAssistant,
    entry: ConfigEntry,
    panel: FakePanel,
    tablet: User,
    hass_admin_user: User,
) -> None:
    """Before disarming: disarming, Stop sirens and the alarm panel without a
    code refuse for the restricted user; arming, Clear calls and everyone
    else as before. Refusals are no activation failures."""
    await restrict(hass, entry, [tablet.id])
    failures = async_capture_events(hass, f"{DOMAIN}_scenario_activation_failed")

    panel.state.area_modes[2] = c.MODE_AWAY
    await refresh(hass, entry)
    await refused(
        hass, entry, AREA_3_SWITCH, "turn_off", tablet, panel, "restricted_user"
    )
    await refused(
        hass,
        entry,
        AREA_3_SELECT,
        "select_option",
        tablet,
        panel,
        "restricted_user",
        option="disarmed",
    )
    await refused(hass, entry, DISARM_BUTTON, "press", tablet, panel, "restricted_user")
    await refused(hass, entry, STOP_SIRENS, "press", tablet, panel, "restricted_user")
    await refused(
        hass, entry, ALARM_PANEL, "alarm_disarm", tablet, panel, "restricted_user"
    )
    assert panel.state.armed_areas() == [3]
    assert failures == []
    with pytest.raises(ServiceValidationError) as err:
        await act(hass, entry, AREA_3_SWITCH, "turn_off", tablet)
    assert str(err.value) == (
        "Area 3: not allowed for restricted users: use the alarm cards"
    )

    # Arming is open with "before disarming"; so is Clear calls
    await act(
        hass, entry, AREA_3_SELECT, "select_option", tablet, option="armed_partial"
    )
    await act(hass, entry, AWAY_BUTTON, "press", tablet)
    assert panel.state.armed_areas() == [1, 2, 3, 4, 5, 6, 7]
    await act(hass, entry, CLEAR_CALLS, "press", tablet)

    # Everyone else: an admin, another user, an automation (no user)
    kitchen = await hass.auth.async_create_user("Kitchen", group_ids=["system-users"])
    await act(hass, entry, AREA_3_SWITCH, "turn_off", hass_admin_user)
    await act(hass, entry, AREA_3_SELECT, "select_option", kitchen, option="disarmed")
    await act(hass, entry, DISARM_BUTTON, "press", None)
    assert panel.state.armed_areas() == []
    await act(hass, entry, STOP_SIRENS, "press", None)


async def test_arming_too(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel, tablet: User
) -> None:
    """Before disarming and arming: arming refuses too."""
    await restrict(hass, entry, [tablet.id], choice="arm_disarm")
    await refused(
        hass, entry, AREA_3_SWITCH, "turn_on", tablet, panel, "restricted_user"
    )
    await refused(hass, entry, AWAY_BUTTON, "press", tablet, panel, "restricted_user")
    await refused(
        hass, entry, ALARM_PANEL, "alarm_arm_away", tablet, panel, "restricted_user"
    )
    assert panel.state.armed_areas() == []


async def test_bypass_refused_while_an_area_is_armed(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel, tablet: User
) -> None:
    """Bypassing a zone of an armed area refuses; in disarmed areas, and
    including a zone, it stays open."""
    await restrict(hass, entry, [tablet.id])
    areas = stored_zone(entry.data[DATA_INITIAL_PANEL_CONFIG], 36).areas
    await act(hass, entry, ZONE_36_SWITCH, "turn_off", tablet)
    assert panel.state.zone_included[35] is False
    await act(hass, entry, ZONE_36_SWITCH, "turn_on", tablet)
    assert panel.state.zone_included[35] is True

    panel.state.area_modes[areas[0] - 1] = c.MODE_AWAY
    await refresh(hass, entry)
    await refused(
        hass, entry, ZONE_36_SWITCH, "turn_off", tablet, panel, "restricted_user"
    )
    assert panel.state.zone_included[35] is True


async def test_alarm_panel_checks_a_code_from_an_action(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel, tablet: User
) -> None:
    """A restricted user's script may pass the code: checked; its keypad
    stays hidden."""
    await restrict(hass, entry, [tablet.id])
    state = hass.states.get(entity_id_for(hass, entry, ALARM_PANEL))
    assert state.attributes["code_format"] is None
    assert state.attributes["code_arm_required"] is False
    panel.state.area_modes[2] = c.MODE_AWAY
    await refresh(hass, entry)
    await refused(
        hass,
        entry,
        ALARM_PANEL,
        "alarm_disarm",
        tablet,
        panel,
        "wrong_code",
        code="4827",
    )
    await act(hass, entry, ALARM_PANEL, "alarm_disarm", tablet, code=CODE)
    assert panel.state.armed_areas() == []


async def test_actions_need_the_code_from_restricted_users(
    hass: HomeAssistant, entry: ConfigEntry, panel: FakePanel, tablet: User
) -> None:
    """arm_area, activate_scenario and alarm_reset: the code from a
    restricted user only."""
    await restrict(hass, entry, [tablet.id])
    as_tablet = Context(user_id=tablet.id)
    panel.state.area_modes[2] = c.MODE_AWAY
    panel.state.area_alarm_memory = 1 << 3
    await refresh(hass, entry)
    calls: list[tuple[str, dict[str, Any]]] = [
        (
            "arm_area",
            {"config_entry_id": entry.entry_id, "areas": [3], "mode": "disarm"},
        ),
        ("activate_scenario", {"config_entry_id": entry.entry_id, "scenario": 2}),
        ("alarm_reset", {"entity_id": entity_id_for(hass, entry, ALARM_PANEL)}),
    ]
    for service, data in calls:
        sent = len(writes(panel))
        for code, key in ((None, "code_required"), ("4827", "wrong_code")):
            extra = {} if code is None else {"code": code}
            with pytest.raises(ServiceValidationError) as err:
                await hass.services.async_call(
                    DOMAIN, service, {**data, **extra}, blocking=True, context=as_tablet
                )
            assert err.value.translation_key == key, service
        assert len(writes(panel)) == sent, service
        await hass.services.async_call(
            DOMAIN, service, {**data, "code": CODE}, blocking=True, context=as_tablet
        )
        assert len(writes(panel)) > sent, service
    assert panel.state.armed_areas() == []
    assert panel.state.area_alarm_memory == 0

    # Arming needs none with "before disarming"; an automation never does
    await hass.services.async_call(
        DOMAIN,
        "arm_area",
        {"config_entry_id": entry.entry_id, "areas": [3], "mode": "total"},
        blocking=True,
        context=as_tablet,
    )
    await hass.services.async_call(
        DOMAIN,
        "arm_area",
        {"config_entry_id": entry.entry_id, "areas": [3], "mode": "disarm"},
        blocking=True,
    )
    assert panel.state.armed_areas() == []


async def test_scenarios_that_switch_an_output_or_are_unknown(
    hass: HomeAssistant,
    entry: ConfigEntry,
    panel: FakePanel,
    tablet: User,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An arming scenario that switches an output needs the code even
    before disarming only; so does one whose record is not known."""
    await restrict(hass, entry, [tablet.id])
    config = entry.data[DATA_INITIAL_PANEL_CONFIG]
    assert guards_for_scenario(config, 1) == {Guard.ARM}
    as_tablet = Context(user_id=tablet.id)

    real = ha_code.scenario_outputs
    monkeypatch.setattr(
        ha_code, "scenario_outputs", lambda stored: dict.fromkeys(real(stored), "O1")
    )
    assert guards_for_scenario(config, 1) == {Guard.ARM, Guard.OUTPUT}
    await refused(hass, entry, AWAY_BUTTON, "press", tablet, panel, "restricted_user")
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(
            DOMAIN,
            "activate_scenario",
            {"config_entry_id": entry.entry_id, "scenario": 1},
            blocking=True,
            context=as_tablet,
        )
    assert err.value.translation_key == "code_required"
    await hass.services.async_call(
        DOMAIN,
        "activate_scenario",
        {"config_entry_id": entry.entry_id, "scenario": 1, "code": CODE},
        blocking=True,
        context=as_tablet,
    )
    assert panel.state.armed_areas() == [1, 2, 3, 4, 5, 6, 7]

    monkeypatch.setattr(ha_code, "scenario_outputs", real)
    monkeypatch.setattr(ha_code, "scenario_area_modes", lambda stored: {})
    assert guards_for_scenario(config, 1) == {Guard.DISARM, Guard.ARM, Guard.OUTPUT}
    await refused(hass, entry, AWAY_BUTTON, "press", tablet, panel, "restricted_user")


# ------------------------------------------------------------------- outputs


async def test_outputs_are_not_available_to_restricted_users(
    hass: HomeAssistant,
    outputs_panel: FakePanel,  # noqa: F811
    tablet: User,
    hass_admin_user: User,
) -> None:
    """Switches and dimmers refuse both ways, whatever the choice; others
    and the mode off as before; the dimmer keeps its last level."""
    from .conftest import add_entry

    entry = await add_entry(hass, outputs_panel)
    await import_outputs(hass, entry, [41, 43])
    gate = ("switch", "_terminal_output_41")
    lounge = ("light", "_terminal_output_43")
    entity_of(hass, "switch", entry, "terminal_output_41")
    for choice in ("disarm", "arm_disarm"):
        await restrict(hass, entry, [tablet.id], choice=choice)
        for entity, service in (
            (gate, "turn_on"),
            (gate, "turn_off"),
            (lounge, "turn_on"),
            (lounge, "turn_off"),
        ):
            await refused(
                hass,
                entry,
                entity,
                service,
                tablet,
                outputs_panel,
                "restricted_user_output",
            )

    # Another user: the dimmer at 50 %, then off
    await act(hass, entry, lounge, "turn_on", hass_admin_user, brightness=128)
    await act(hass, entry, lounge, "turn_off", hass_admin_user)
    await refused(
        hass,
        entry,
        lounge,
        "turn_on",
        tablet,
        outputs_panel,
        "restricted_user_output",
        brightness=255,
    )
    await act(hass, entry, lounge, "turn_on", None)  # the last level: 50 %
    assert outputs_panel.state.outputs[42] == 50
    await act(hass, entry, gate, "turn_on", None)
    assert outputs_panel.state.outputs[40] == 1

    # The mode off: open again
    await restrict(hass, entry, [tablet.id], choice="off", code=None)
    await act(hass, entry, gate, "turn_off", tablet)
    assert outputs_panel.state.outputs[40] == 0
    await unload_all(hass)


# ----------------------------------------------------------------- wrong codes


async def test_too_many_wrong_codes(
    hass: HomeAssistant,
    entry: ConfigEntry,
    panel: FakePanel,
    tablet: User,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The 5th wrong code in a row: a 60 s wait for that user only, right
    codes refused too; an event per wrong code, a notification for the
    wait; the code never in the log."""
    kitchen = await hass.auth.async_create_user("Kitchen", group_ids=["system-users"])
    await restrict(hass, entry, [tablet.id, kitchen.id])
    clock = [1000.0]
    monkeypatch.setattr(ha_code, "_now", lambda: clock[0])
    events = async_capture_events(hass, EVENT_WRONG_CODE)
    notified: list[tuple[str, str]] = []
    monkeypatch.setattr(
        ha_code.persistent_notification,
        "async_create",
        lambda hass, message, title, notification_id: notified.append((title, message)),
    )
    caplog.set_level(logging.DEBUG)

    async def disarm(user: User, code: str) -> None:
        await hass.services.async_call(
            DOMAIN,
            "arm_area",
            {
                "config_entry_id": entry.entry_id,
                "areas": [3],
                "mode": "disarm",
                "code": code,
            },
            blocking=True,
            context=Context(user_id=user.id),
        )

    async def refusal(user: User, code: str) -> str | None:
        with pytest.raises(ServiceValidationError) as err:
            await disarm(user, code)
        return err.value.translation_key

    assert [await refusal(tablet, "9999") for _ in range(5)] == ["wrong_code"] * 4 + [
        "too_many_wrong_codes"
    ]
    assert await refusal(tablet, CODE) == "too_many_wrong_codes"
    await disarm(kitchen, CODE)  # not waiting

    assert len(events) == 5
    assert events[0].data == {
        "config_entry_id": entry.entry_id,
        "target": "Area 3",
        "source": "action",
        "user_id": tablet.id,
        "waiting": False,
    }
    assert events[-1].data["waiting"] is True
    assert notified == [
        (
            "Test Panel: too many wrong codes",
            f"{tablet.name} entered a wrong code 5 times in a row on Test Panel. "
            "Their codes are refused for 60 seconds.",
        )
    ]
    assert not shows("9999", caplog.text)
    assert not shows(CODE, caplog.text)

    clock[0] += 61
    await disarm(tablet, CODE)  # the wait is over; a right code counts again
    assert await refusal(tablet, "9999") == "wrong_code"


async def test_codes_sent_together_are_checked_one_at_a_time(
    hass: HomeAssistant,
    entry: ConfigEntry,
    panel: FakePanel,
    tablet: User,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Ten wrong codes sent at once: only five are compared, the rest wait;
    another restricted user is not held up."""
    kitchen = await hass.auth.async_create_user("Kitchen", group_ids=["system-users"])
    await restrict(hass, entry, [tablet.id, kitchen.id])
    compared: list[str] = []
    real = ha_code.code_matches

    def counting(stored: Any, code: str) -> bool:
        compared.append(code)
        return real(stored, code)

    monkeypatch.setattr(ha_code, "code_matches", counting)
    sent = len(writes(panel))

    async def disarm(user: User, code: str) -> None:
        await hass.services.async_call(
            DOMAIN,
            "arm_area",
            {
                "config_entry_id": entry.entry_id,
                "areas": [3],
                "mode": "disarm",
                "code": code,
            },
            blocking=True,
            context=Context(user_id=user.id),
        )

    results = await asyncio.gather(
        *(disarm(tablet, f"9{n:03}") for n in range(10)), return_exceptions=True
    )
    keys = [getattr(result, "translation_key", result) for result in results]
    assert len(compared) == 5
    assert keys.count("wrong_code") == 4
    assert keys.count("too_many_wrong_codes") == 6
    assert len(writes(panel)) == sent

    # The other user's right code is compared and accepted
    await disarm(kitchen, CODE)
    assert compared[-1] == CODE


# ----------------------------------------------------------------- websocket


async def ws(client: Any, message: dict[str, Any]) -> dict[str, Any]:
    await client.send_json_auto_id(message)
    return await client.receive_json()


@pytest.mark.real_http
async def test_dashboard_reply_per_viewer(
    hass: HomeAssistant,
    outputs_panel: FakePanel,  # noqa: F811
    tablet: User,
    hass_ws_client: WebSocketGenerator,
    tablet_token: str,
) -> None:
    """A restricted viewer: the keypad to show, no outputs; others: no
    code, the outputs. What each scenario does."""
    from .conftest import add_entry

    entry = await add_entry(hass, outputs_panel)
    await import_outputs(hass, entry, [41, 43])
    await restrict(hass, entry, [tablet.id])
    message = {"type": f"{DOMAIN}/dashboard"}

    admin = (await ws(await hass_ws_client(hass), message))["result"]["panels"][0]
    assert admin["code"] is None
    assert len(admin["outputs"]) == 2
    assert admin["scenarios"][0]["guards"] == ["arm"]

    client = await hass_ws_client(hass, tablet_token)
    viewer = (await ws(client, message))["result"]["panels"][0]
    assert viewer["code"] == {"format": "number", "arm": False}
    assert viewer["outputs"] == []
    assert viewer["thermostats"] == admin["thermostats"]
    assert not shows(CODE, json.dumps(viewer))
    assert entry.data[CONF_CODE_HASH]["hash"] not in json.dumps(viewer)
    await unload_all(hass)


@pytest.mark.real_http
async def test_command_from_the_cards(
    hass: HomeAssistant,
    entry: ConfigEntry,
    panel: FakePanel,
    tablet: User,
    hass_ws_client: WebSocketGenerator,
    tablet_token: str,
) -> None:
    """The cards' command with the connection's user: the code checked for
    a restricted user; the same command for others needs none."""
    await restrict(hass, entry, [tablet.id])
    client = await hass_ws_client(hass, tablet_token)
    base = {"type": COMMAND, "entry_id": entry.entry_id}
    panel.state.area_modes[2] = c.MODE_AWAY
    await refresh(hass, entry)

    reply = await ws(client, {**base, "area_modes": {"3": "disarm"}})
    assert not reply["success"]
    assert reply["error"]["translation_key"] == "code_required"
    reply = await ws(client, {**base, "area_modes": {"3": "disarm"}, "code": "4827"})
    assert reply["error"]["translation_key"] == "wrong_code"
    assert panel.state.armed_areas() == [3]
    reply = await ws(client, {**base, "area_modes": {"3": "disarm"}, "code": CODE})
    assert reply["success"]
    assert panel.state.armed_areas() == []

    # Arming before disarming only: no code
    assert (await ws(client, {**base, "scenario": 1}))["success"]
    assert panel.state.armed_areas() == [1, 2, 3, 4, 5, 6, 7]
    reply = await ws(client, {**base, "scenario": 2})
    assert reply["error"]["translation_key"] == "code_required"
    assert (await ws(client, {**base, "scenario": 2, "code": CODE}))["success"]
    assert panel.state.armed_areas() == []

    # Stop sirens, and bypassing a zone of an armed area
    reply = await ws(client, {**base, "stop_sirens": True})
    assert reply["error"]["translation_key"] == "code_required"
    assert (await ws(client, {**base, "stop_sirens": True, "code": CODE}))["success"]
    areas = stored_zone(entry.data[DATA_INITIAL_PANEL_CONFIG], 36).areas
    panel.state.area_modes[areas[0] - 1] = c.MODE_AWAY
    await refresh(hass, entry)
    reply = await ws(client, {**base, "bypass_zone": 36})
    assert reply["error"]["translation_key"] == "code_required"
    assert (await ws(client, {**base, "bypass_zone": 36, "code": CODE}))["success"]
    assert panel.state.zone_included[35] is False
    reply = await ws(client, {**base, "bypass_zone": 999})
    assert reply["error"]["translation_key"] == "zone_not_imported"
    reply = await ws(
        client,
        {**base, "area_modes": {"3": "total"}, "force": True, "bypass_not_ready": True},
    )
    assert reply["error"]["code"] == "invalid_format"

    # An admin: no code
    admin = await hass_ws_client(hass)
    assert (await ws(admin, {**base, "area_modes": {"1": "disarm"}}))["success"]


# ------------------------------------------------- diagnostics and the report


async def test_no_code_hash_or_user_ids_in_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry, tablet: User
) -> None:
    """The report shows the choice and how many users, never the hash, the
    salt, the code or the users' IDs."""
    await restrict(hass, entry, [tablet.id])
    stored = entry.data[CONF_CODE_HASH]
    report = await async_get_config_entry_diagnostics(hass, entry)
    text = json.dumps(report)
    for secret in (stored["hash"], stored["salt"], tablet.id):
        assert secret not in text
    assert not shows(CODE, text)
    options = report["integration"]["options"]
    assert options["code_required"] == "disarm"
    assert options["restricted_users"] == 1
