"""Arm with bypass (bypass_not_ready) and a mode per area (area_modes).

The fake 1050's zones 1-20 are in area 1 (terminal slots 0-19) and zone 37
in area 3; scenario 1 arms areas 1-7.
"""

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import issue_registry as ir
import pytest
from pytest_homeassistant_custom_component.common import async_capture_events
import voluptuous as vol

from custom_components.inim_smartliving_alarm.api import (
    BypassFirst,
    BypassZone,
    ProgrammingModeError,
    SmartLivingPanel,
)
from custom_components.inim_smartliving_alarm.const import (
    DATA_BYPASS_MEMORY,
    DOMAIN,
)
from custom_components.inim_smartliving_alarm.errors import (
    BypassNotPossibleError,
    CommandRefusedError,
    ZonesNotReadyError,
)
from custom_components.inim_smartliving_alarm.protocol.commands import ArmMode
from custom_components.inim_smartliving_alarm.transport.smartlan_si import (
    SmartLanSiTransport,
)

from .conftest import add_entry
from .fake_panel import FakePanel, const as c

pytestmark = pytest.mark.usefixtures("socket_enabled")

EVENT = "inim_smartliving_alarm_zones_not_ready"
UNBYPASSABLE = (0x04, 0)
VIEWABLE_DELAYED = 2


def log_commands(fake: FakePanel) -> list[tuple]:
    """Record the arming, scenario and bypass commands the fake panel runs,
    in order: ("bypass", slot, bypass?), ("arm", areas), ("scenario", n)."""
    log: list[tuple] = []
    state = fake.state
    bypass, arm, scenario = (
        state.execute_bypass,
        state.execute_arm,
        state.execute_scenario,
    )

    def logged_bypass(payload: bytes) -> int:
        log.append(("bypass", payload[6], payload[8] == 1))
        return bypass(payload)

    def logged_arm(payload: bytes) -> int:
        log.append(("arm", state._scenario_actions(payload[6:14])))
        return arm(payload)

    def logged_scenario(payload: bytes) -> int:
        log.append(("scenario", payload[6]))
        return scenario(payload)

    state.execute_bypass = logged_bypass
    state.execute_arm = logged_arm
    state.execute_scenario = logged_scenario
    return log


def refuse_bypass(fake: FakePanel, slot: int, *, include: bool | None = None) -> None:
    """The panel refuses bypass commands for one slot (include: only the
    include, or only the bypass; None: both)."""
    original = fake.state.execute_bypass

    def refusing(payload: bytes) -> int:
        if payload[6] == slot and (include is None or include == (payload[8] == 0)):
            return c.RESULT_NOT_ENABLED
        return original(payload)

    fake.state.execute_bypass = refusing


def make_panel(fake: FakePanel) -> SmartLivingPanel:
    return SmartLivingPanel(SmartLanSiTransport(fake.host, fake.port), "1234")


def first(zones: frozenset[int], record: list) -> BypassFirst:
    return BypassFirst(
        tuple(BypassZone(zone, zone) for zone in sorted(zones)),  # slot = terminal
        bypassed=lambda zone: record.append(("bypassed", zone)),
        included=lambda zone: record.append(("included", zone)),
    )


# --------------------------------------------------------------------- API


async def test_api_bypasses_then_arms(fake_panel: FakePanel) -> None:
    """Each zone is bypassed, then the area armed, in one session."""
    fake_panel.state.zone_states[0] = c.ZONE_ALARM
    fake_panel.state.zone_states[1] = c.ZONE_TAMPER
    log = log_commands(fake_panel)
    seen: list = []
    panel = make_panel(fake_panel)
    try:
        result = await panel.arm_areas(
            {1: ArmMode.AWAY}, on_not_ready=lambda zones: first(zones, seen)
        )
    finally:
        await panel.close()
    assert result.ok
    assert log == [("bypass", 0, True), ("bypass", 1, True), ("arm", {1: 1})]
    assert seen == [("bypassed", 0), ("bypassed", 1)]
    assert fake_panel.state.zone_included[0:2] == [False, False]
    assert fake_panel.state.armed_areas() == [1]


async def test_api_bypass_refused_includes_again(fake_panel: FakePanel) -> None:
    """A bypass refused: the zones bypassed before are included again and
    the area is not armed."""
    fake_panel.state.zone_states[0] = c.ZONE_ALARM
    fake_panel.state.zone_states[1] = c.ZONE_ALARM
    refuse_bypass(fake_panel, 1)
    log = log_commands(fake_panel)
    seen: list = []
    panel = make_panel(fake_panel)
    try:
        result = await panel.arm_areas(
            {1: ArmMode.AWAY}, on_not_ready=lambda zones: first(zones, seen)
        )
    finally:
        await panel.close()
    assert not result.ok
    assert log == [("bypass", 0, True), ("bypass", 1, True), ("bypass", 0, False)]
    assert seen == [("bypassed", 0), ("included", 0)]
    assert fake_panel.state.zone_included[0:2] == [True, True]
    assert fake_panel.state.armed_areas() == []


async def test_api_arming_refused_includes_again(fake_panel: FakePanel) -> None:
    fake_panel.state.zone_states[0] = c.ZONE_ALARM
    fake_panel.state.execute_arm = lambda payload: c.RESULT_CODE_NOT_ENABLED
    seen: list = []
    panel = make_panel(fake_panel)
    try:
        result = await panel.arm_areas(
            {1: ArmMode.AWAY}, on_not_ready=lambda zones: first(zones, seen)
        )
    finally:
        await panel.close()
    assert result.reason == "code_not_enabled"
    assert seen == [("bypassed", 0), ("included", 0)]
    assert fake_panel.state.zone_included[0]


async def test_api_failure_while_arming_includes_again(fake_panel: FakePanel) -> None:
    """Programming mode starting with the arming: the error stands, and the
    includes that follow are tried (here they fail too, as the panel ignores
    commands in programming mode)."""
    fake_panel.state.zone_states[0] = c.ZONE_ALARM
    bypass = fake_panel.state.execute_bypass

    def bypass_then_programming(payload: bytes) -> int:
        result = bypass(payload)
        fake_panel.state.enter_programming_on_command = True
        return result

    fake_panel.state.execute_bypass = bypass_then_programming
    seen: list = []
    panel = make_panel(fake_panel)
    try:
        with pytest.raises(ProgrammingModeError):
            await panel.arm_areas(
                {1: ArmMode.AWAY}, on_not_ready=lambda zones: first(zones, seen)
            )
    finally:
        await panel.close()
    assert seen == [("bypassed", 0)]
    assert not fake_panel.state.zone_included[0]


async def test_api_scenario_bypasses_then_activates(fake_panel: FakePanel) -> None:
    fake_panel.state.zone_states[36] = c.ZONE_ALARM  # area 3
    log = log_commands(fake_panel)
    panel = make_panel(fake_panel)
    try:
        result = await panel.activate_scenario(
            0,
            on_not_ready=lambda zones: BypassFirst((BypassZone(36, 112),)),
        )
    finally:
        await panel.close()
    assert result.ok
    assert log == [("bypass", 112, True), ("scenario", 0)]


async def test_api_reinclude_zones(fake_panel: FakePanel) -> None:
    """Only the zones still bypassed get the command; refusals are kept."""
    fake_panel.state.zone_included[0] = False
    fake_panel.state.zone_included[2] = False
    refuse_bypass(fake_panel, 2)
    log = log_commands(fake_panel)
    panel = make_panel(fake_panel)
    try:
        result = await panel.reinclude_zones(
            [BypassZone(0, 0), BypassZone(1, 1), BypassZone(2, 2)]
        )
    finally:
        await panel.close()
    assert result.already_included == {1}
    assert result.included == {0}
    assert set(result.refused) == {2}
    assert log == [("bypass", 0, False), ("bypass", 2, False)]


# ----------------------------------------------------------------- actions


async def arm_area(hass: HomeAssistant, entry: ConfigEntry, **data: Any) -> None:
    await hass.services.async_call(
        DOMAIN,
        "arm_area",
        {"config_entry_id": entry.entry_id, **data},
        blocking=True,
    )


async def activate(hass: HomeAssistant, entry: ConfigEntry, **data: Any) -> None:
    await hass.services.async_call(
        DOMAIN,
        "activate_scenario",
        {"config_entry_id": entry.entry_id, **data},
        blocking=True,
    )


def remembered(hass: HomeAssistant, entry: ConfigEntry) -> dict[int, Any]:
    memory = hass.data[DOMAIN][entry.entry_id][DATA_BYPASS_MEMORY]
    return {record.zone: record for record in memory.zones}


async def entry_with(
    hass: HomeAssistant,
    panel: FakePanel,
    *,
    zone_types: dict[int, int] | None = None,
    zone_options: dict[int, tuple[int, int]] | None = None,
    pin: str = "1234",
) -> ConfigEntry:
    """An entry on the fake 1050, its zones (0-based) programmed first."""
    for index, zone_type in (zone_types or {}).items():
        mask = panel.state.zone_areas[index]
        options = (zone_options or {}).get(index, (0, 0))
        panel.state.zone_records[index] = bytes(
            (mask & 0xFF, mask >> 8, zone_type, *options, 3, 5, 30, 1)
        )
    for index, options in (zone_options or {}).items():
        panel.state.zone_options[index] = options
    return await add_entry(hass, panel, pin=pin)


async def test_arm_with_bypass(hass: HomeAssistant, panel: FakePanel) -> None:
    """Zone 1 open is bypassed; zone 2, delayed viewable and open, is left as
    it is although the panel lists it; the event, the notification and the
    memory say so."""
    entry = await entry_with(hass, panel, zone_types={1: VIEWABLE_DELAYED})
    panel.state.zone_states[0] = c.ZONE_ALARM
    panel.state.zone_states[1] = c.ZONE_ALARM
    log = log_commands(panel)
    events = async_capture_events(hass, EVENT)
    await arm_area(hass, entry, areas=[1], mode="total", bypass_not_ready=True)
    await hass.async_block_till_done()

    assert log == [("bypass", 0, True), ("arm", {1: 1})]
    assert panel.state.armed_areas() == [1]
    [event] = events
    assert event.data["action"] == "armed_with_bypass"
    assert [zone["zone_id"] for zone in event.data["zones"]] == [1, 2]
    assert event.data["bypassed"] == [{"zone_id": 1, "zone_name": "Zone 1"}]
    record = remembered(hass, entry)[1]
    assert record.armed_seen and not record.refused
    assert record.areas == (1,)
    assert set(remembered(hass, entry)) == {1}
    notifications = hass.data["persistent_notification"]
    [note] = [
        value
        for key, value in notifications.items()
        if key.endswith("_armed_with_bypass")
    ]
    assert "Zone 1 (1)" in note["message"]
    assert "Zone 2 (2)" in note["message"]  # left as it is


async def test_scenario_with_bypass(hass: HomeAssistant, panel: FakePanel) -> None:
    entry = await add_entry(hass, panel)
    panel.state.zone_states[36] = c.ZONE_ALARM
    log = log_commands(panel)
    events = async_capture_events(hass, EVENT)
    await activate(hass, entry, scenario=1, bypass_not_ready=True)
    assert log == [("bypass", 112, True), ("scenario", 0)]
    assert events[0].data["action"] == "armed_with_bypass"
    assert set(remembered(hass, entry)) == {37}


async def test_ready_zones_send_as_usual(hass: HomeAssistant, panel: FakePanel) -> None:
    """Nothing not ready: armed at once, no event, nothing remembered."""
    entry = await add_entry(hass, panel)
    events = async_capture_events(hass, EVENT)
    await arm_area(hass, entry, areas=[1], mode="total", bypass_not_ready=True)
    assert panel.state.armed_areas() == [1]
    assert not events
    assert not remembered(hass, entry)


async def test_unbypassable_zone_refuses(hass: HomeAssistant, panel: FakePanel) -> None:
    entry = await entry_with(hass, panel, zone_options={2: UNBYPASSABLE})
    panel.state.zone_states[0] = c.ZONE_ALARM
    panel.state.zone_states[2] = c.ZONE_ALARM
    log = log_commands(panel)
    with pytest.raises(BypassNotPossibleError) as err:
        await arm_area(hass, entry, areas=[1], mode="total", bypass_not_ready=True)
    assert err.value.translation_key == "bypass_not_possible"
    assert err.value.zones == (3,)
    assert log == []
    assert not remembered(hass, entry)


async def test_delayed_zone_refuses_instant(
    hass: HomeAssistant, panel: FakePanel
) -> None:
    """A delayed zone left as it is would stop instant arming: nothing sent."""
    entry = await entry_with(hass, panel, zone_types={1: 3})  # route
    panel.state.zone_states[1] = c.ZONE_ALARM
    log = log_commands(panel)
    with pytest.raises(BypassNotPossibleError) as err:
        await arm_area(hass, entry, areas=[1], mode="instant", bypass_not_ready=True)
    assert err.value.translation_key == "bypass_delayed_instant"
    assert err.value.zones == (2,)
    assert log == []
    # In total mode the route zone is not listed at all
    await arm_area(hass, entry, areas=[1], mode="total", bypass_not_ready=True)
    assert log == [("arm", {1: 1})]


async def test_zone_outside_the_user_code_refuses(
    hass: HomeAssistant, panel: FakePanel
) -> None:
    """User code 3 (PIN 5678) has area 1 only: scenario 1 lists zone 21 of
    area 2, which its code may not bypass."""
    entry = await add_entry(hass, panel, pin="5678")
    panel.state.zone_states[20] = c.ZONE_ALARM
    log = log_commands(panel)
    with pytest.raises(BypassNotPossibleError) as err:
        await activate(hass, entry, scenario=1, bypass_not_ready=True)
    assert err.value.zones == (21,)
    assert log == []


async def test_failed_arming_forgets_included_zones(
    hass: HomeAssistant, panel: FakePanel
) -> None:
    entry = await add_entry(hass, panel)
    panel.state.zone_states[0] = c.ZONE_ALARM
    panel.state.execute_arm = lambda payload: c.RESULT_CODE_NOT_ENABLED
    with pytest.raises(CommandRefusedError):
        await arm_area(hass, entry, areas=[1], mode="total", bypass_not_ready=True)
    assert panel.state.zone_included[0]
    assert not remembered(hass, entry)


async def test_failed_rollback_is_remembered(
    hass: HomeAssistant, panel: FakePanel
) -> None:
    """Arming refused and the include refused too: the zone stays remembered,
    not seen armed, with the repair issue naming it."""
    entry = await add_entry(hass, panel)
    panel.state.zone_states[0] = c.ZONE_ALARM
    panel.state.execute_arm = lambda payload: c.RESULT_CODE_NOT_ENABLED
    refuse_bypass(panel, 0, include=True)
    with pytest.raises(CommandRefusedError):
        await arm_area(hass, entry, areas=[1], mode="total", bypass_not_ready=True)
    record = remembered(hass, entry)[1]
    assert record.refused and not record.armed_seen
    issue = ir.async_get(hass).async_get_issue(
        DOMAIN, f"zones_still_bypassed_{entry.entry_id}"
    )
    assert issue is not None
    assert issue.translation_placeholders["zones"] == "Zone 1"


@pytest.mark.parametrize(
    "data",
    [
        {"areas": [1], "mode": "total", "force": True, "bypass_not_ready": True},
        {"areas": [1]},
        {"mode": "total"},
        {},
        {"areas": [1], "mode": "total", "area_modes": {"2": "total"}},
        {"area_modes": {}},
        {"area_modes": {"1": "keep"}},
        {"area_modes": {"0": "total"}},
    ],
)
async def test_arm_area_schema(
    hass: HomeAssistant, panel: FakePanel, data: dict[str, Any]
) -> None:
    entry = await add_entry(hass, panel)
    with pytest.raises(vol.Invalid):
        await arm_area(hass, entry, **data)


async def test_activate_scenario_schema(hass: HomeAssistant, panel: FakePanel) -> None:
    entry = await add_entry(hass, panel)
    with pytest.raises(vol.Invalid):
        await activate(hass, entry, scenario=1, force=True, bypass_not_ready=True)


async def test_area_modes(hass: HomeAssistant, panel: FakePanel) -> None:
    """A mode per area in one command; areas left out keep their mode."""
    entry = await add_entry(hass, panel)
    panel.state.area_modes[2] = c.MODE_AWAY  # area 3 armed
    panel.state.area_modes[4] = c.MODE_STAY  # area 5 armed, left out
    log = log_commands(panel)
    await arm_area(
        hass,
        entry,
        area_modes={"1": "partial", 2: "total", "3": "disarm", "4": "instant"},
    )
    assert log == [("arm", {1: 2, 2: 1, 3: 4, 4: 3})]
    assert panel.state.area_modes[0:5] == [
        c.MODE_STAY,
        c.MODE_AWAY,
        c.MODE_DISARMED,
        c.MODE_INSTANT,
        c.MODE_STAY,
    ]


async def test_area_modes_checks_each_area(
    hass: HomeAssistant, panel: FakePanel
) -> None:
    """An area not imported, or zones not ready in one of the areas armed,
    refuse the whole command."""
    entry = await add_entry(hass, panel)
    with pytest.raises(HomeAssistantError):
        await arm_area(hass, entry, area_modes={"1": "total", "15": "total"})
    panel.state.zone_states[36] = c.ZONE_ALARM  # area 3
    log = log_commands(panel)
    with pytest.raises(HomeAssistantError):
        await arm_area(hass, entry, area_modes={"1": "total", "3": "partial"})
    assert log == []
    await arm_area(
        hass, entry, area_modes={"1": "total", "3": "partial"}, bypass_not_ready=True
    )
    assert log == [("bypass", 112, True), ("arm", {1: 1, 3: 2})]


async def test_area_modes_instant_with_delayed_zone(
    hass: HomeAssistant, panel: FakePanel
) -> None:
    """Only the areas armed in instant mode count for a delayed zone."""
    entry = await entry_with(hass, panel, zone_types={36: 1})  # zone 37 delayed
    panel.state.zone_states[36] = c.ZONE_ALARM
    with pytest.raises(BypassNotPossibleError):
        await arm_area(
            hass,
            entry,
            area_modes={"1": "total", "3": "instant"},
            bypass_not_ready=True,
        )
    log = log_commands(panel)
    await arm_area(
        hass, entry, area_modes={"1": "instant", "3": "total"}, bypass_not_ready=True
    )
    assert log == [("arm", {1: 3, 3: 1})]


# ------------------------------------------- zones of areas armed together


@pytest.fixture
async def shared(hass: HomeAssistant, panel: FakePanel) -> ConfigEntry:
    """Zone 1 in areas 1 and 3, open: each area's own read leaves it out
    while the other area stays disarmed."""
    panel.state.zone_areas[0] = 0b101
    entry = await add_entry(hass, panel)
    panel.state.zone_states[0] = c.ZONE_ALARM
    await hass.data[DOMAIN][entry.entry_id]["coordinator"].async_refresh()
    return entry


async def test_shared_zone_refused(
    hass: HomeAssistant, panel: FakePanel, shared: ConfigEntry
) -> None:
    """Areas 1 and 3 armed together: zone 1 is not ready, the command is
    refused and the event lists it."""
    events = async_capture_events(hass, EVENT)
    log = log_commands(panel)
    with pytest.raises(ZonesNotReadyError) as err:
        await arm_area(hass, shared, areas=[1, 3], mode="total")
    assert err.value.zones == (1,)
    assert log == []
    assert [zone["zone_id"] for zone in events[0].data["zones"]] == [1]
    with pytest.raises(ZonesNotReadyError):
        await arm_area(hass, shared, area_modes={"1": "total", "3": "partial"})


async def test_shared_zone_bypassed(
    hass: HomeAssistant, panel: FakePanel, shared: ConfigEntry
) -> None:
    log = log_commands(panel)
    await arm_area(hass, shared, areas=[1, 3], mode="total", bypass_not_ready=True)
    assert log == [("bypass", 0, True), ("arm", {1: 1, 3: 1})]
    assert remembered(hass, shared)[1].areas == (1, 3)


async def test_shared_zone_one_area_only(
    hass: HomeAssistant, panel: FakePanel, shared: ConfigEntry
) -> None:
    """Area 1 alone, area 3 disarmed: the zone does not count; armed."""
    await arm_area(hass, shared, areas=[1], mode="total")
    assert panel.state.armed_areas() == [1]


async def test_shared_zone_other_area_armed(
    hass: HomeAssistant, panel: FakePanel, shared: ConfigEntry
) -> None:
    """Area 3 armed already: area 1's own read lists the zone."""
    panel.state.area_modes[2] = c.MODE_AWAY
    await hass.data[DOMAIN][shared.entry_id]["coordinator"].async_refresh()
    with pytest.raises(ZonesNotReadyError) as err:
        await arm_area(hass, shared, areas=[1], mode="total")
    assert err.value.zones == (1,)


async def test_arming_accepted_moves_since(
    hass: HomeAssistant, panel: FakePanel
) -> None:
    """Only readings that start after the arming was accepted are used."""
    entry = await add_entry(hass, panel)
    panel.state.zone_states[0] = c.ZONE_ALARM
    memory = hass.data[DOMAIN][entry.entry_id][DATA_BYPASS_MEMORY]
    times = iter([10.0, 20.0])
    memory._coordinator.polling_time = lambda: next(times)
    await arm_area(hass, entry, areas=[1], mode="total", bypass_not_ready=True)
    assert remembered(hass, entry)[1].since == 20.0
