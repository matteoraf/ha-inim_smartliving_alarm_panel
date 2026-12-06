"""The prediction of the zones the panel lists as not ready.

First the rule case by case, then the prediction against the fake panel's
own not-ready reply (written separately in tests/fake_panel) over many
states.
"""

import random

import pytest

from custom_components.inim_smartliving_alarm.protocol.commands import ArmMode
from custom_components.inim_smartliving_alarm.protocol.config import (
    ZoneConfig,
    ZoneType,
    decode_zone_records,
    is_zone_terminal,
    zone_terminal,
)
from custom_components.inim_smartliving_alarm.protocol.model import (
    SMARTLIVING_1050_FW6,
)
from custom_components.inim_smartliving_alarm.protocol.not_ready import (
    ZoneNow,
    predict_not_ready,
)
from custom_components.inim_smartliving_alarm.protocol.status import (
    AreaMode,
    ZoneState,
    decode_not_ready_zones,
)

from .fake_panel import const as c
from .fake_panel.state import PanelState

INTERIOR = 0x01
AUTOBYPASS = 0x02
TEST = 0x10
NO_ARMING_IF_NOT_READY = 0x02  # options 2

DISARMED = dict.fromkeys(range(1, 11), AreaMode.DISARMED)


def zone(
    zone_type: ZoneType | int = ZoneType.INSTANT,
    *,
    areas: frozenset[int] = frozenset({1}),
    options: int = 0,
    options2: int = 0,
    state: ZoneState | None = ZoneState.ALARM,
    included: bool | None = True,
    exists: bool = True,
) -> ZoneNow:
    return ZoneNow(
        ZoneConfig(areas, zone_type, options, options2, 3, 5, 30, 1),
        exists,
        state,
        included,
    )


def listed(
    item: ZoneNow,
    target: dict[int, ArmMode],
    areas: dict[int, AreaMode] | None = None,
) -> bool:
    return predict_not_ready([item], {**DISARMED, **(areas or {})}, target) == {0}


def test_zone_config_delayed() -> None:
    """Delayed, delayed viewable and route zones have the entry and exit times."""
    for zone_type in ZoneType:
        expected = zone_type in (
            ZoneType.DELAYED,
            ZoneType.VIEWABLE_DELAYED,
            ZoneType.ROUTE,
        )
        assert zone(zone_type).config.delayed is expected, zone_type
    assert not zone(99).config.delayed


# (zone type, options, options 2) -> listed for total, partial, instant
KINDS = [
    ("instant", ZoneType.INSTANT, 0, 0, (True, True, True)),
    ("instant interior", ZoneType.INSTANT, INTERIOR, 0, (True, False, False)),
    ("delayed", ZoneType.DELAYED, 0, 0, (False, False, True)),
    ("delayed interior", ZoneType.DELAYED, INTERIOR, 0, (False, False, True)),
    ("viewable delayed", ZoneType.VIEWABLE_DELAYED, 0, 0, (True, True, True)),
    (
        "viewable delayed interior",
        ZoneType.VIEWABLE_DELAYED,
        INTERIOR,
        0,
        (True, False, False),
    ),
    ("route", ZoneType.ROUTE, 0, 0, (False, False, True)),
    ("route interior", ZoneType.ROUTE, INTERIOR, 0, (False, False, False)),
    ("24 h", ZoneType.H24, 0, 0, (False, False, False)),
    (
        "24 h, no arming if not ready",
        ZoneType.H24,
        0,
        NO_ARMING_IF_NOT_READY,
        (True, True, True),
    ),
    ("automation", ZoneType.AUTOMATION, 0, 0, (False, False, False)),
    (
        "automation, no arming if not ready",
        ZoneType.AUTOMATION,
        0,
        NO_ARMING_IF_NOT_READY,
        (True, True, True),
    ),
    (
        "interior, no arming if not ready",
        ZoneType.INSTANT,
        INTERIOR,
        NO_ARMING_IF_NOT_READY,
        (True, True, True),
    ),
    (
        "delayed, no arming if not ready",
        ZoneType.DELAYED,
        0,
        NO_ARMING_IF_NOT_READY,
        (True, True, True),
    ),
    ("arm zone", ZoneType.ARM, 0, NO_ARMING_IF_NOT_READY, (False, False, False)),
    ("unknown type", 13, 0, 0, (False, False, False)),
]


@pytest.mark.parametrize(
    ("zone_type", "options", "options2", "expected"),
    [kind[1:] for kind in KINDS],
    ids=[kind[0] for kind in KINDS],
)
def test_kind_and_mode(
    zone_type: int, options: int, options2: int, expected: tuple[bool, ...]
) -> None:
    item = zone(zone_type, options=options, options2=options2)
    modes = (ArmMode.AWAY, ArmMode.STAY, ArmMode.INSTANT)
    assert tuple(listed(item, {1: mode}) for mode in modes) == expected


@pytest.mark.parametrize(
    "item",
    [
        zone(state=ZoneState.STANDBY),
        zone(state=None),
        zone(included=False),
        zone(included=None),
        zone(options=TEST),
        zone(options=AUTOBYPASS),
        zone(exists=False),
        zone(areas=frozenset()),
    ],
    ids=[
        "at rest",
        "state unknown",
        "bypassed",
        "inclusion unknown",
        "in test",
        "autobypass",
        "not a zone terminal",
        "no areas",
    ],
)
def test_never_listed(item: ZoneNow) -> None:
    assert not listed(item, {1: ArmMode.AWAY})


@pytest.mark.parametrize("state", [ZoneState.ALARM, ZoneState.TAMPER, ZoneState.SHORT])
def test_any_state_but_rest(state: ZoneState) -> None:
    assert listed(zone(state=state), {1: ArmMode.AWAY})


def test_autobypass_without_reinclude_is_listed() -> None:
    """The reply lists zones autobypassed without re-include on restore
    (the arming itself skips them): the prediction follows the reply."""
    assert listed(zone(options2=0x01), {1: ArmMode.AWAY})


def test_shared_zone() -> None:
    """A zone of areas 1 and 2 counts only when both end up armed."""
    shared = zone(areas=frozenset({1, 2}))
    assert not listed(shared, {1: ArmMode.AWAY})
    assert listed(shared, {1: ArmMode.AWAY, 2: ArmMode.AWAY})
    assert listed(shared, {1: ArmMode.AWAY}, {2: AreaMode.STAY})
    # One of its areas disarmed by the target
    assert not listed(shared, {1: ArmMode.AWAY, 2: ArmMode.DISARM}, {2: AreaMode.AWAY})


def test_areas_not_changed() -> None:
    """Arming an area in the mode it is in already changes nothing; KEEP and
    disarming arm nothing."""
    item = zone()
    assert not listed(item, {1: ArmMode.AWAY}, {1: AreaMode.AWAY})
    assert listed(item, {1: ArmMode.AWAY}, {1: AreaMode.STAY})
    assert not listed(item, {1: ArmMode.KEEP})
    assert not listed(item, {1: ArmMode.DISARM})
    assert not listed(item, {})
    # Area mode not known: taken as changing
    assert predict_not_ready([item], {}, {1: ArmMode.AWAY}) == {0}


def test_interior_with_any_partial_area() -> None:
    """An interior zone is left out as soon as any area of the target arms
    partial or instant, not only its own."""
    item = zone(options=INTERIOR)
    assert listed(item, {1: ArmMode.AWAY})
    assert not listed(item, {1: ArmMode.AWAY, 2: ArmMode.STAY})


def test_delayed_counts_its_own_areas_instant() -> None:
    """A delayed zone needs one of its own areas armed instant."""
    item = zone(ZoneType.DELAYED)
    assert not listed(item, {1: ArmMode.AWAY, 2: ArmMode.INSTANT})
    shared = zone(ZoneType.ROUTE, areas=frozenset({1, 2}))
    assert listed(shared, {1: ArmMode.AWAY, 2: ArmMode.INSTANT})


def test_several_zones() -> None:
    zones = [
        zone(),
        None,
        zone(state=ZoneState.STANDBY),
        zone(areas=frozenset({2})),
    ]
    assert predict_not_ready(zones, DISARMED, {1: ArmMode.AWAY}) == {0}
    assert predict_not_ready(zones, DISARMED, {1: ArmMode.AWAY, 2: ArmMode.STAY}) == {
        0,
        3,
    }


# --------------------------------------------- against the fake panel's reply

LAYOUT = c.LAYOUT_1050
TYPES = [*range(0, 9), 13]


def random_panel(rng: random.Random) -> PanelState:
    """A 1050 with random zone programming, states and area modes."""
    state = PanelState()
    for terminal in range(LAYOUT.terminals):
        state.terminal_types[terminal] = rng.choice(
            [
                c.TERMINAL_INPUT,
                c.TERMINAL_INPUT,
                c.TERMINAL_DOUBLE,
                c.TERMINAL_IN_OUT,
                c.TERMINAL_OUTPUT,
                c.TERMINAL_NULL,
            ]
        )
    for index in range(LAYOUT.zones):
        mask = 0
        for _ in range(rng.choice([0, 1, 1, 1, 2, 3])):
            mask |= 1 << rng.randrange(LAYOUT.areas)
        options = rng.choice([0, 0, INTERIOR, AUTOBYPASS, TEST, INTERIOR | TEST])
        options2 = rng.choice([0, 0, 0, NO_ARMING_IF_NOT_READY, 0x01])
        state.zone_areas[index] = mask
        state.zone_records[index] = bytes(
            (mask & 0xFF, mask >> 8, rng.choice(TYPES), options, options2, 3, 5, 30, 1)
        )
        state.zone_states[index] = rng.choice(
            [c.ZONE_REST, c.ZONE_REST, c.ZONE_ALARM, c.ZONE_TAMPER, c.ZONE_SHORT]
        )
        state.zone_included[index] = rng.random() > 0.2
    for area in range(LAYOUT.areas):
        state.area_modes[area] = rng.choice(
            [c.MODE_DISARMED, c.MODE_DISARMED, c.MODE_AWAY, c.MODE_STAY, c.MODE_INSTANT]
        )
    for index in range(c.NUM_SCENARIOS):
        record = bytearray(LAYOUT.scenario_record_length)
        for area in range(1, LAYOUT.areas + 1):
            mode = rng.choice([0, 0, 1, 2, 3, 4])
            record[(area - 1) // 2] |= mode << 4 if area % 2 == 0 else mode
        state.scenario_records[index] = bytes(record)
    return state


def zones_of(state: PanelState) -> list[ZoneNow]:
    """The fake panel's zones as the integration sees them."""
    model = SMARTLIVING_1050_FW6
    records = b"".join(
        state._zone_record(index).ljust(model.zone_record_length, b"\0")
        for index in range(model.zones)
    )
    found = []
    for index, record in enumerate(decode_zone_records(records, model)):
        terminal, second = zone_terminal(index, model.terminals)
        found.append(
            ZoneNow(
                record,
                is_zone_terminal(state.terminal_types[terminal], second),
                ZoneState(state.zone_states[index]),
                state.zone_included[index],
            )
        )
    return found


def reply(state: PanelState, selector: int) -> frozenset[int]:
    model = SMARTLIVING_1050_FW6
    data = state.not_ready_zones(selector, model.zone_bitmap_length)
    return decode_not_ready_zones(data, model)


@pytest.mark.parametrize("seed", range(40))
def test_prediction_matches_the_reply(seed: int) -> None:
    """Every scenario and every area in every arming mode, on random panels."""
    state = random_panel(random.Random(seed))
    zones = zones_of(state)
    areas = {area + 1: AreaMode(mode) for area, mode in enumerate(state.area_modes)}
    for scenario in range(c.NUM_SCENARIOS):
        target = {
            area: ArmMode(mode)
            for area, mode in state._scenario_actions(
                state.scenario_records[scenario]
            ).items()
        }
        assert predict_not_ready(zones, areas, target) == reply(
            state, 0x80 | scenario
        ), (seed, "scenario", scenario)
    for area in range(LAYOUT.areas):
        for mode in (ArmMode.AWAY, ArmMode.STAY, ArmMode.INSTANT):
            selector = area | (int(mode) - 1) << 5
            assert predict_not_ready(zones, areas, {area + 1: mode}) == reply(
                state, selector
            ), (seed, "area", area + 1, mode)


def test_random_panels_list_zones() -> None:
    """The comparison is not empty: the random panels do list zones."""
    total = 0
    for seed in range(40):
        state = random_panel(random.Random(seed))
        selectors = [0x80 | scenario for scenario in range(c.NUM_SCENARIOS)]
        selectors += [
            area | mode << 5 for area in range(LAYOUT.areas) for mode in range(3)
        ]
        total += sum(len(reply(state, selector)) for selector in selectors)
    assert total > 1000
