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

// Home Assistant as generate() sees it: the command's reply, the language,
// and whether the frontend formats entity names (2026.4 and later)
function fakeHass(reply, { language = "en", entityNames = true } = {}) {
  const calls = [];
  return {
    calls,
    config: { version: "2026.11.1" },
    ...(entityNames ? { formatEntityName: () => "" } : {}),
    locale: { language },
    states: {},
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

// Each section by its heading, or by its card's type when it has none
function headings(view) {
  return view.sections.map((section) => section.cards[0].heading ?? section.cards[0].type);
}

const PANEL_CARD = "custom:inim-smartliving-alarm-card";
const AREA_CARD = "custom:inim-smartliving-area-card";
const ZONES_CARD = "custom:inim-smartliving-zones-card";
const EVENTS_CARD = "custom:inim-smartliving-events-card";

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
    PANEL_CARD,
    "Areas",
    "Zones",
    "Outputs and climate",
    EVENTS_CARD,
  ]);
});

test("header badge: the supply voltage with its name", async () => {
  const [view] = (await generateDashboard({}, fakeHass({ panels: [homePanel()] }))).views;
  assert.equal(view.badges.length, 1);
  const [voltage] = view.badges;
  assert.equal(voltage.entity, "sensor.home_supply_voltage");
  assert.equal(voltage.show_name, true);
  assert.equal(voltage.show_state, true);
});

test("panel card at the top, full width, for the panel's entry", async () => {
  const [view] = (await generateDashboard({}, fakeHass({ panels: [homePanel()] }))).views;
  const [section] = view.sections;
  assert.equal(section.column_span, 4);
  assert.deepEqual(section.cards, [
    { type: PANEL_CARD, entry_id: "entry1", grid_options: { columns: "full" } },
  ]);
  // It shows the alarm panel, scenarios, faults, sirens and calls: no other
  // card does
  const cards = view.sections.flatMap((item) => item.cards);
  for (const entity of [
    "alarm_control_panel.home",
    "button.home_scenario_0",
    "binary_sensor.home_fault",
    "button.home_stop_sirens",
  ]) {
    assert.ok(!cards.some((card) => card.entity === entity), entity);
  }
});

test("areas: an area card per area", async () => {
  const [view] = (await generateDashboard({}, fakeHass({ panels: [homePanel()] }))).views;
  const [title, ...cards] = sectionByHeading(view, "Areas").cards;
  assert.equal(title.type, "heading");
  assert.deepEqual(cards, [
    { type: AREA_CARD, entry_id: "entry1", area: 1, grid_options: { columns: 12 } },
    { type: AREA_CARD, entry_id: "entry1", area: 2, grid_options: { columns: 12 } },
  ]);
});

test("zones: a zones card per group, named after its area, two columns wide", async () => {
  const [view] = (await generateDashboard({}, fakeHass({ panels: [homePanel()] }))).views;
  const section = sectionByHeading(view, "Zones");
  // Two columns of the view, so that a card shows its zones in two columns;
  // a narrower section after it fills the gap before it
  assert.equal(section.column_span, 2);
  assert.equal(view.dense_section_placement, true);
  assert.equal(sectionByHeading(view, "Areas").column_span, undefined);
  const cards = section.cards.slice(1);
  assert.deepEqual(cards, [
    {
      type: ZONES_CARD,
      entry_id: "entry1",
      zones: [1, 2],
      title: "Ground floor",
      grid_options: { columns: "full" },
    },
    {
      type: ZONES_CARD,
      entry_id: "entry1",
      zones: [9],
      title: "Other zones",
      grid_options: { columns: "full" },
    },
  ]);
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

test("a restricted user: no outputs, the thermostats under Climate", async () => {
  // The command leaves the outputs out for a restricted user
  const panel = homePanel({ code: { format: "number", arm: false }, outputs: [] });
  const [view] = (await generateDashboard({}, fakeHass({ panels: [panel] }))).views;
  assert.equal(sectionByHeading(view, "Outputs and climate"), undefined);
  const [title, ...cards] = sectionByHeading(view, "Climate").cards;
  assert.equal(title.icon, "mdi:thermostat");
  assert.deepEqual(
    cards.map((card) => card.entity),
    ["climate.home_thermostat_1", "climate.home_thermostat_2"]
  );
  assert.ok(cards.every((card) => card.tap_action === undefined));
});

test("the section's heading follows what it holds", async () => {
  const heads = async (overrides, language = "en") => {
    const reply = { panels: [homePanel(overrides)] };
    const [view] = (await generateDashboard({}, fakeHass(reply, { language }))).views;
    return headings(view).filter((text) => /Outputs|Climate|Uscite|Clima/.test(text));
  };
  assert.deepEqual(await heads({}), ["Outputs and climate"]);
  assert.deepEqual(await heads({ thermostats: [] }), ["Outputs and climate"]);
  assert.deepEqual(await heads({ outputs: [] }), ["Climate"]);
  assert.deepEqual(await heads({ outputs: [] }, "it"), ["Clima"]);
  assert.deepEqual(await heads({ outputs: [], thermostats: [] }), []);
});

function entityCards(view) {
  const cards = view.sections.flatMap((section) => section.cards);
  return [...view.badges, ...cards.filter((card) => card.entity)];
}

test("entity cards show the entity's own name, without the panel's", async () => {
  // Home Assistant's translated entity names, or the user's own, are kept
  const [view] = (await generateDashboard({}, fakeHass({ panels: [homePanel()] }))).views;
  const cards = entityCards(view);
  assert.equal(cards.length, 6);
  for (const card of cards) {
    assert.deepEqual(card.name, { type: "entity" }, card.entity);
  }
});

test("before Home Assistant 2026.4 the cards show the entity's full name", async () => {
  const hass = fakeHass({ panels: [homePanel()] }, { entityNames: false });
  const [view] = (await generateDashboard({}, hass)).views;
  for (const card of entityCards(view)) {
    assert.equal(card.name, undefined, card.entity);
  }
});

test("panel events: the events card, full width", async () => {
  const [view] = (await generateDashboard({}, fakeHass({ panels: [homePanel()] }))).views;
  const section = view.sections.at(-1);
  assert.equal(section.column_span, 4);
  assert.deepEqual(section.cards, [
    { type: EVENTS_CARD, entry_id: "entry1", grid_options: { columns: "full" } },
  ]);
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
  // The panel card is always there; no events card without the sensor
  assert.deepEqual(headings(view), [PANEL_CARD, "Zones"]);
  assert.equal(view.badges, undefined);
  assert.equal(view.sections[1].cards[1].title, "Area 1");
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

test("Italian: headings and names follow the language", async () => {
  const hass = fakeHass({ panels: [homePanel()] }, { language: "it" });
  const [view] = (await generateDashboard({}, hass)).views;
  assert.deepEqual(headings(view), [PANEL_CARD, "Aree", "Zone", "Uscite e clima", EVENTS_CARD]);
  const zones = sectionByHeading(view, "Zone").cards;
  assert.equal(zones[1].title, "Ground floor");
  assert.equal(zones[2].title, "Altre zone");
});

test("languages: a region is ignored, an unknown language falls back to English", () => {
  assert.equal(texts("it-IT").areas, "Aree");
  assert.equal(texts("de").areas, "Areas");
  assert.equal(texts(undefined).areas, "Areas");
});
