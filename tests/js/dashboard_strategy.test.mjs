// The dashboard strategy's generate(), with replies like the integration's
// websocket command gives. Run with Node's own test runner: node --test

import assert from "node:assert/strict";
import { test } from "node:test";

import {
  WS_TYPE,
  generateDashboard,
  texts,
} from "../../custom_components/inim_smartliving_alarm/frontend/inim-smartliving.js";

// A panel as the command returns it, with everything the dashboard shows
function homePanel(overrides = {}) {
  return {
    entry_id: "entry1",
    device_id: "device1",
    title: "Home",
    alarm_panel: "alarm_control_panel.home",
    active_scenario: "sensor.home_active_scenario",
    supply_voltage: "sensor.home_supply_voltage",
    fault: "binary_sensor.home_fault",
    faults: [
      "binary_sensor.home_mains_failure",
      "binary_sensor.home_battery_failure",
    ],
    event_log: "sensor.home_event_log",
    commands: {
      stop_sirens: "button.home_stop_sirens",
      clear_call_queue: "button.home_clear_call_queue",
    },
    scenarios: [
      { number: 1, label: "Away", button: "button.home_scenario_0", active: "binary_sensor.home_scenario_0_active", actions: { 1: "total", 2: "total" } },
      { number: 2, label: "Disarm", button: "button.home_scenario_1", active: "binary_sensor.home_scenario_1_active", actions: { 1: "disarm", 2: "disarm" } },
      { number: 3, label: "", button: "button.home_scenario_2", active: null, actions: {} },
    ],
    areas: [
      {
        number: 1,
        label: "Ground floor",
        select: "select.home_area_1_arming_mode",
        switch: "switch.home_area_1",
        alarm: "binary_sensor.home_area_1_alarm",
        tamper: "binary_sensor.home_area_1_tamper",
        alarm_memory: "binary_sensor.home_area_1_triggered",
      },
      {
        number: 2,
        label: "",
        select: null,
        switch: "switch.home_area_2",
        alarm: null,
        tamper: null,
        alarm_memory: null,
      },
    ],
    zone_groups: [
      {
        area: 1,
        label: "Ground floor",
        zones: [
          { number: 1, label: "Front door", sensor: "binary_sensor.home_zone_1", included: "switch.home_zone_1" },
          { number: 2, label: "", sensor: "binary_sensor.home_zone_2", included: null },
        ],
      },
      {
        area: null,
        label: "",
        zones: [{ number: 9, label: "Garage", sensor: null, included: "switch.home_zone_9" }],
      },
    ],
    outputs: [
      { number: 5, fixed: null, label: "Garden lights", entity: "light.home_garden_lights", dimmer: true },
      { number: 11, fixed: 1, label: "", entity: "switch.home_o1", dimmer: false },
      { number: 6, fixed: null, label: "", entity: "switch.home_output_6", dimmer: false },
    ],
    thermostats: [
      { keypad: 1, label: "Hall", entity: "climate.home_thermostat_1" },
      { keypad: 2, label: "", entity: "climate.home_thermostat_2" },
    ],
    ...overrides,
  };
}

// An empty panel: only what every panel has, nothing imported
function barePanel(overrides = {}) {
  return {
    entry_id: "entry2",
    device_id: "device2",
    title: "Office",
    alarm_panel: null,
    active_scenario: null,
    supply_voltage: null,
    fault: null,
    faults: [],
    event_log: null,
    commands: {},
    scenarios: [],
    areas: [],
    zone_groups: [],
    outputs: [],
    thermostats: [],
    ...overrides,
  };
}

const MODES = ["disarmed", "armed_total", "armed_partial", "armed_instant"];

// Home Assistant as generate() sees it: the command's reply, the language,
// its version, the alarm panel's and the area's states, and whether the
// frontend formats entity names (2026.4 and later)
function fakeHass(
  reply,
  { language = "en", version = "2026.11.1", features = 3, entityNames = true } = {}
) {
  const calls = [];
  return {
    calls,
    config: { version },
    ...(entityNames ? { formatEntityName: () => "" } : {}),
    formatEntityState: (_stateObj, state) => `Mode ${state}`,
    locale: { language },
    states: {
      "alarm_control_panel.home": { attributes: { supported_features: features } },
      "select.home_area_1_arming_mode": { state: "disarmed", attributes: { options: MODES } },
    },
    async callWS(message) {
      calls.push(message);
      if (reply instanceof Error) throw reply;
      return reply;
    },
  };
}

function sectionByHeading(view, text) {
  return view.sections.find((section) => section.cards[0].heading === text);
}

function headings(view) {
  return view.sections.map((section) => section.cards[0].heading);
}

test("one panel: one sections view with every section in order", async () => {
  const hass = fakeHass({ panels: [homePanel()] });
  const dashboard = await generateDashboard({ type: "custom:inim-smartliving" }, hass);

  assert.deepEqual(hass.calls, [{ type: WS_TYPE }]);
  assert.equal(dashboard.views.length, 1);
  const [view] = dashboard.views;
  assert.equal(view.type, "sections");
  assert.equal(view.title, "Home");
  assert.equal(view.path, "home");
  assert.deepEqual(headings(view), [
    "Panel",
    "Scenarios",
    "Areas",
    "Zones",
    "Outputs and climate",
    "Faults",
    "Panel events",
  ]);
});

test("header badges: active scenario, supply voltage, fault or no faults", async () => {
  const [view] = (await generateDashboard({}, fakeHass({ panels: [homePanel()] }))).views;
  const [scenario, voltage, fault, noFaults] = view.badges;
  assert.equal(view.badges.length, 4);
  for (const [badge, entity] of [
    [scenario, "sensor.home_active_scenario"],
    [voltage, "sensor.home_supply_voltage"],
  ]) {
    assert.equal(badge.entity, entity);
    assert.equal(badge.show_name, true);
    assert.equal(badge.show_state, true);
  }
  // Red with its name while the panel reports a fault
  assert.equal(fault.entity, "binary_sensor.home_fault");
  assert.equal(fault.color, "red");
  assert.equal(fault.show_name, true);
  assert.equal(fault.show_state, false);
  assert.deepEqual(fault.visibility, [
    { condition: "state", entity: "binary_sensor.home_fault", state: "on" },
  ]);
  // Green "No faults" while it reports none, coloured through the voltage
  // sensor (a badge is coloured only while its entity is on)
  assert.equal(noFaults.name, "No faults");
  assert.equal(noFaults.color, "green");
  assert.equal(noFaults.entity, "sensor.home_supply_voltage");
  assert.equal(noFaults.show_state, false);
  assert.deepEqual(noFaults.tap_action, {
    action: "more-info",
    entity: "binary_sensor.home_fault",
  });
  assert.deepEqual(noFaults.visibility, [
    { condition: "state", entity: "binary_sensor.home_fault", state: "off" },
  ]);
});

test("no faults badge: coloured through another sensor, else the fault sensor", async () => {
  const noFaults = async (overrides) =>
    (await generateDashboard({}, fakeHass({ panels: [homePanel(overrides)] }))).views[0]
      .badges.at(-1);
  assert.equal(
    (await noFaults({ supply_voltage: null })).entity,
    "sensor.home_active_scenario"
  );
  assert.equal(
    (await noFaults({ supply_voltage: null, active_scenario: null })).entity,
    "binary_sensor.home_fault"
  );
});

test("panel section: alarm panel card with the supported modes, confirmed buttons", async () => {
  // arm home, arm away, arm night and arm vacation
  const hass = fakeHass({ panels: [homePanel()] }, { features: 1 | 2 | 4 | 32 });
  const [view] = (await generateDashboard({}, hass)).views;
  const [, alarm, sirens, calls] = sectionByHeading(view, "Panel").cards;
  assert.equal(alarm.type, "alarm-panel");
  assert.equal(alarm.entity, "alarm_control_panel.home");
  assert.deepEqual(alarm.states, ["arm_home", "arm_away", "arm_night", "arm_vacation"]);
  assert.equal(sirens.entity, "button.home_stop_sirens");
  assert.equal(sirens.tap_action.perform_action, "button.press");
  // Each asks with its own question
  assert.deepEqual(sirens.tap_action.confirmation, {
    text: "Stop the sirens and reset the alarms?",
  });
  assert.deepEqual(sirens.icon_tap_action, sirens.tap_action);
  assert.equal(calls.entity, "button.home_clear_call_queue");
  assert.deepEqual(calls.tap_action.confirmation, {
    text: "Clear the calls the panel still has to make?",
  });
});

test("scenarios: a tile per scenario, two per row, lit while active, that presses its button", async () => {
  const [view] = (await generateDashboard({}, fakeHass({ panels: [homePanel()] }))).views;
  const tiles = sectionByHeading(view, "Scenarios").cards.slice(1);
  // Named as on the panel, by number without a label; on the scenario's
  // active sensor, or its button when that sensor is disabled
  assert.deepEqual(
    tiles.map((tile) => [tile.entity, tile.name, tile.icon]),
    [
      ["binary_sensor.home_scenario_0_active", "Away", "mdi:shield-lock-outline"],
      ["binary_sensor.home_scenario_1_active", "Disarm", "mdi:shield-off-outline"],
      ["button.home_scenario_2", "Scenario 3", "mdi:play-box-outline"],
    ]
  );
  assert.deepEqual(
    tiles.map((tile) => tile.tap_action.confirmation.text),
    ["Activate scenario Away?", "Activate scenario Disarm?", "Activate scenario 3?"]
  );
  for (const tile of tiles) {
    assert.equal(tile.hide_state, true);
    // Half the section: the tile's own width
    assert.equal(tile.grid_options, undefined);
  }
  assert.deepEqual(tiles[0].tap_action, {
    action: "perform-action",
    perform_action: "button.press",
    target: { entity_id: "button.home_scenario_0" },
    confirmation: { text: "Activate scenario Away?" },
  });
  assert.deepEqual(tiles[0].icon_tap_action, tiles[0].tap_action);
});

test("areas: each area's heading with badges while on, then its modes as buttons", async () => {
  const [view] = (await generateDashboard({}, fakeHass({ panels: [homePanel()] }))).views;
  const [title, heading1, first, heading2, second, ...rest] = sectionByHeading(view, "Areas").cards;
  assert.equal(title.badges, undefined);
  assert.equal(heading1.type, "heading");
  assert.equal(heading1.heading_style, "subtitle");
  assert.equal(heading1.heading, "Ground floor");
  assert.deepEqual(
    heading1.badges.map((badge) => [badge.entity, badge.state_content, badge.visibility[0].state]),
    [
      ["binary_sensor.home_area_1_alarm", "name", "on"],
      ["binary_sensor.home_area_1_tamper", "name", "on"],
      ["binary_sensor.home_area_1_triggered", "name", "on"],
    ]
  );
  // The area's name again (a tile's first line is a name), its mode under
  // it, and a button per mode with the current one highlighted (Home
  // Assistant's own select buttons)
  assert.equal(first.type, "tile");
  assert.equal(first.entity, "select.home_area_1_arming_mode");
  assert.equal(first.name, "Ground floor");
  assert.equal(first.hide_state, undefined);
  assert.deepEqual(first.features, [{ type: "select-options", style: "buttons" }]);
  assert.deepEqual(first.grid_options, { columns: 12 });
  // Without its select (disabled), an area gets its switch; no sensors, no
  // badges
  assert.equal(heading2.heading, "Area 2");
  assert.equal(heading2.badges, undefined);
  assert.equal(second.entity, "switch.home_area_2");
  assert.equal(second.name, "Area 2");
  assert.deepEqual(second.tap_action, { action: "toggle" });
  assert.deepEqual(rest, []);
});

test("areas before Home Assistant 2026.10: one button card per mode", async () => {
  for (const version of ["2026.9.4", "2025.12.0", ""]) {
    const hass = fakeHass({ panels: [homePanel()] }, { version });
    const [view] = (await generateDashboard({}, hass)).views;
    const [, heading, area, ...buttons] = sectionByHeading(view, "Areas").cards;
    assert.equal(heading.heading, "Ground floor", version);
    assert.equal(heading.badges.length, 3);
    assert.equal(area.entity, "select.home_area_1_arming_mode", version);
    assert.equal(area.name, "Ground floor");
    assert.equal(area.features, undefined);
    const modes = buttons.slice(0, 4);
    assert.deepEqual(
      modes.map((button) => [button.type, button.name, button.tap_action.data.option]),
      MODES.map((mode) => ["button", `Mode ${mode}`, mode])
    );
    assert.deepEqual(modes[1].tap_action, {
      action: "perform-action",
      perform_action: "select.select_option",
      target: { entity_id: "select.home_area_1_arming_mode" },
      data: { option: "armed_total" },
    });
    for (const button of modes) {
      assert.deepEqual(button.grid_options, { columns: 3, rows: 1 });
      assert.equal(button.show_icon, false);
    }
    assert.equal(buttons[4].heading, "Area 2");
    assert.equal(buttons[5].entity, "switch.home_area_2");
  }
});

test("zones: grouped by area, with a labelled Included switch", async () => {
  const [view] = (await generateDashboard({}, fakeHass({ panels: [homePanel()] }))).views;
  const cards = sectionByHeading(view, "Zones").cards.slice(1);
  assert.deepEqual(
    cards.map((card) => card.heading ?? [card.type, card.entity]),
    [
      "Ground floor",
      ["tile", "binary_sensor.home_zone_1"],
      ["tile", "switch.home_zone_1"],
      ["tile", "switch.home_zone_1"],
      ["tile", "binary_sensor.home_zone_2"],
      "Other zones",
      ["tile", "switch.home_zone_9"],
    ]
  );
  // Next to the zone, one of two "Included" tiles: a switched-on toggle
  // while the zone is included, a switched-off one otherwise
  const [zone, on, off] = cards.slice(1, 4);
  assert.equal(zone.grid_options, undefined);
  assert.deepEqual(
    [on, off].map((tile) => [tile.name, tile.icon, tile.visibility]),
    [
      [
        "Included",
        "mdi:toggle-switch",
        [{ condition: "state", entity: "switch.home_zone_1", state: "on" }],
      ],
      [
        "Included",
        "mdi:toggle-switch-off-outline",
        [{ condition: "state", entity: "switch.home_zone_1", state_not: "on" }],
      ],
    ]
  );
  for (const tile of [on, off]) {
    assert.equal(tile.hide_state, true);
    assert.equal(tile.grid_options, undefined);
    assert.deepEqual(tile.tap_action, { action: "toggle" });
    assert.deepEqual(tile.icon_tap_action, { action: "toggle" });
  }
  // A zone without its sensor: its switch, under the switch's own name
  assert.equal(cards[6].name.type, "entity");
  assert.deepEqual(cards[6].tap_action, { action: "toggle" });
});

test("outputs and climate: tiles that toggle, brightness for dimmers, thermostats", async () => {
  const [view] = (await generateDashboard({}, fakeHass({ panels: [homePanel()] }))).views;
  const cards = sectionByHeading(view, "Outputs and climate").cards.slice(1);
  assert.deepEqual(
    cards.map((card) => [card.type, card.entity]),
    [
      ["tile", "light.home_garden_lights"],
      ["tile", "switch.home_o1"],
      ["tile", "switch.home_output_6"],
      ["tile", "climate.home_thermostat_1"],
      ["tile", "climate.home_thermostat_2"],
    ]
  );
  assert.deepEqual(cards[0].features, [{ type: "light-brightness" }]);
  assert.equal(cards[1].features, undefined);
  assert.deepEqual(cards[1].tap_action, { action: "toggle" });
  // Thermostats: tiles as wide as the outputs', with the temperature
  for (const tile of cards.slice(3)) {
    assert.equal(tile.grid_options, undefined);
    assert.deepEqual(tile.state_content, ["state", "current_temperature"]);
  }
});

function entityCards(view) {
  const cards = view.sections.flatMap((section) => section.cards);
  return [
    ...view.badges,
    ...cards.filter((card) => card.entity),
    ...cards.flatMap((card) => card.badges || []),
  ];
}

// The texts that name cards instead of their entity's name
const OWN_NAMES = ["Away", "Disarm", "Scenario 3", "Ground floor", "Area 2", "Included", "No faults"];

test("entity cards show the entity's own name, without the panel's", async () => {
  // Home Assistant's translated entity names, or the user's own, are kept;
  // scenarios and areas are named as on the panel
  const [view] = (await generateDashboard({}, fakeHass({ panels: [homePanel()] }))).views;
  const cards = entityCards(view);
  const own = cards.filter((card) => typeof card.name === "string");
  assert.deepEqual(new Set(own.map((card) => card.name)), new Set(OWN_NAMES));
  const named = cards.filter((card) => typeof card.name !== "string");
  assert.equal(named.length, 20);
  for (const card of named) {
    assert.deepEqual(card.name, { type: "entity" }, card.entity);
  }
});

test("before Home Assistant 2026.4 the cards show the entity's full name", async () => {
  const hass = fakeHass({ panels: [homePanel()] }, { entityNames: false });
  const [view] = (await generateDashboard({}, hass)).views;
  for (const card of entityCards(view)) {
    if (typeof card.name === "string") continue;
    assert.equal(card.name, undefined, card.entity);
  }
});

test("faults: shown only while the Fault sensor is on", async () => {
  const [view] = (await generateDashboard({}, fakeHass({ panels: [homePanel()] }))).views;
  const section = sectionByHeading(view, "Faults");
  assert.deepEqual(section.visibility, [
    { condition: "state", entity: "binary_sensor.home_fault", state: "on" },
  ]);
  const [, fault, mains] = section.cards;
  assert.equal(fault.entity, "binary_sensor.home_fault");
  assert.equal(mains.entity, "binary_sensor.home_mains_failure");
  assert.equal(mains.visibility[0].entity, "binary_sensor.home_mains_failure");
});

test("panel events: a Markdown table per day from the event log sensor", async () => {
  const [view] = (await generateDashboard({}, fakeHass({ panels: [homePanel()] }))).views;
  const section = sectionByHeading(view, "Panel events");
  assert.equal(section.column_span, 2);
  const card = section.cards[1];
  assert.equal(card.type, "markdown");
  assert.match(card.content, /state_attr\('sensor\.home_event_log', 'event_log'\)/);
  assert.match(card.content, /\| Time \| Event \| Where \| Who \| How \|/);
  assert.match(card.content, /'Today'/);
  assert.match(card.content, /e\.description_local/);
  assert.match(card.content, /No events yet\./);
});

test("two panels: one view each, both asked for in one command", async () => {
  const hass = fakeHass({ panels: [homePanel(), barePanel()] });
  const dashboard = await generateDashboard({}, hass);
  assert.equal(hass.calls.length, 1);
  assert.deepEqual(
    dashboard.views.map((view) => [view.title, view.path]),
    [
      ["Home", "home"],
      ["Office", "office"],
    ]
  );
});

test("two panels with the same name get different paths", async () => {
  const hass = fakeHass({ panels: [homePanel(), barePanel({ title: "Home" })] });
  const dashboard = await generateDashboard({}, hass);
  assert.deepEqual(
    dashboard.views.map((view) => view.path),
    ["home", "home-2"]
  );
});

test("one panel picked in the settings: its entry is asked for", async () => {
  const hass = fakeHass({ panels: [barePanel()] });
  await generateDashboard({ type: "custom:inim-smartliving", entry_id: "entry2" }, hass);
  assert.deepEqual(hass.calls, [{ type: WS_TYPE, entry_id: "entry2" }]);
});

test("sections with nothing to show are left out", async () => {
  const hass = fakeHass({
    panels: [barePanel({ zone_groups: [{ area: 1, label: "", zones: [{ number: 4, label: "", sensor: "binary_sensor.office_zone_4", included: null }] }] })],
  });
  const [view] = (await generateDashboard({}, hass)).views;
  assert.deepEqual(headings(view), ["Zones"]);
  assert.equal(view.badges, undefined);
  assert.equal(view.sections[0].cards[1].heading, "Area 1");
});

test("no panel loaded: a view that says so", async () => {
  const [view] = (await generateDashboard({}, fakeHass({ panels: [] }))).views;
  assert.equal(view.sections[0].cards[0].type, "markdown");
  assert.match(view.sections[0].cards[0].content, /No Inim SmartLiving panel is loaded/);
});

test("a panel that is gone: a view that says so", async () => {
  const hass = fakeHass(new Error("Panel not found"));
  const [view] = (await generateDashboard({ entry_id: "gone" }, hass)).views;
  assert.match(view.sections[0].cards[0].content, /not set up any more/);
});

test("Italian: headings, names, labels and the events table follow the language", async () => {
  const hass = fakeHass({ panels: [homePanel()] }, { language: "it" });
  const [view] = (await generateDashboard({}, hass)).views;
  assert.deepEqual(headings(view), [
    "Centrale",
    "Scenari",
    "Aree",
    "Zone",
    "Uscite e clima",
    "Guasti",
    "Eventi della centrale",
  ]);
  const zones = sectionByHeading(view, "Zone").cards;
  assert.equal(zones[1].heading, "Ground floor");
  assert.equal(zones[6].heading, "Altre zone");
  assert.equal(sectionByHeading(view, "Aree").cards[3].heading, "Area 2");
  assert.equal(sectionByHeading(view, "Aree").cards[4].name, "Area 2");
  assert.equal(sectionByHeading(view, "Scenari").cards[3].name, "Scenario 3");
  assert.equal(zones[3].name, "Inclusa");
  assert.equal(view.badges.at(-1).name, "Nessun guasto");
  const scenarios = sectionByHeading(view, "Scenari").cards;
  assert.equal(scenarios[1].tap_action.confirmation.text, "Attivare lo scenario Away?");
  assert.equal(scenarios[3].tap_action.confirmation.text, "Attivare lo scenario 3?");
  const [, , sirens, calls] = sectionByHeading(view, "Centrale").cards;
  assert.equal(sirens.tap_action.confirmation.text, "Fermare le sirene e azzerare gli allarmi?");
  assert.equal(
    calls.tap_action.confirmation.text,
    "Cancellare le chiamate che la centrale deve ancora fare?"
  );
  const events = sectionByHeading(view, "Eventi della centrale").cards[1].content;
  assert.match(events, /\| Ora \| Evento \| Dove \| Chi \| Come \|/);
  assert.match(events, /'Oggi'/);
  assert.match(events, /'Ieri'/);
});

test("languages: a region is ignored, an unknown language falls back to English", () => {
  assert.equal(texts("it-IT").panel, "Centrale");
  assert.equal(texts("de").panel, "Panel");
  assert.equal(texts(undefined).panel, "Panel");
});
