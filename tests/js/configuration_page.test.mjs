// The configuration page's functions that turn the integration's reply into
// the tabs, with the demo panel's reply (configuration_demo.json) and every
// key the command can return (configuration_keys.json); both files are
// checked against the integration by its Python tests. Run with Node's own
// test runner: node --test

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import {
  TABS,
  TEXTS,
  WS_TYPE,
  areaRows,
  clockText,
  deviceCards,
  formatDateTime,
  formatTime,
  nowState,
  offsetText,
  outputRows,
  overviewCards,
  pollingText,
  profileTimeZone,
  ranges,
  scenarioTable,
  texts,
  word,
  zoneFilters,
  zoneRows,
} from "../../custom_components/inim_smartliving_alarm/frontend/inim-smartliving-panel.js";

const json = (name) => JSON.parse(readFileSync(new URL(name, import.meta.url), "utf8"));
const KEYS = json("./configuration_keys.json");
const DEMO = json("./configuration_demo.json");

// A fresh copy of the demo panel, changed as a test needs
function demo(changes = {}) {
  return { ...structuredClone(DEMO.panels[0]), ...changes };
}

const en = texts("en");
const it = texts("it-IT");

// The value of a card's row, by its label
function row(card, label) {
  const found = card.rows.find(([name]) => name === label);
  assert.ok(found, `no row ${label}`);
  return found[1];
}

// Every text key of an object, nested ("words.zoneType.instant")
function paths(object, prefix = "") {
  return Object.entries(object).flatMap(([key, value]) =>
    value && typeof value === "object" && !Array.isArray(value)
      ? paths(value, `${prefix}${key}.`)
      : [`${prefix}${key}`],
  );
}

// ----------------------------------------------------------------- texts

test("the command and the tabs", () => {
  assert.equal(WS_TYPE, "inim_smartliving_alarm/configuration");
  assert.deepEqual(TABS, [
    "overview",
    "areas",
    "zones",
    "scenarios",
    "outputs",
    "devices",
    "private",
  ]);
});

test("English and Italian have the same texts", () => {
  assert.deepEqual(paths(TEXTS.it).sort(), paths(TEXTS.en).sort());
});

test("every key the command can return has English and Italian words", () => {
  for (const [group, keys] of Object.entries(KEYS)) {
    for (const key of keys) {
      for (const t of [en, it]) {
        assert.equal(
          typeof t.words[group]?.[key],
          "string",
          `${t === en ? "en" : "it"}: no word for ${group}.${key}`,
        );
      }
    }
  }
});

test("the language follows Home Assistant's, English otherwise", () => {
  assert.equal(texts("it"), TEXTS.it);
  assert.equal(texts("IT-ch"), TEXTS.it);
  assert.equal(texts("de"), TEXTS.en);
  assert.equal(texts(undefined), TEXTS.en);
});

test("a key without a word is shown as it is", () => {
  assert.equal(word(en, "zoneType", "delayed"), "Delayed");
  assert.equal(word(it, "zoneType", "delayed"), "Ritardata");
  assert.equal(word(en, "zoneType", 42), "42");
  assert.equal(word(en, "zoneType", null), "—");
});

// ------------------------------------------------------------- formats

test("times, ranges, the panel clock and polling", () => {
  assert.equal(formatTime({ value: 30, unit: "s" }, en), "30 s");
  assert.equal(formatTime({ value: 2, unit: "min" }, it), "2 min");
  assert.equal(formatTime({ value: 0, unit: "s" }, en), "Not used");
  assert.equal(formatTime(undefined, en), "—");
  assert.equal(ranges([7, 5, 6, 9, 11, 12]), "5-7, 9, 11, 12");
  assert.equal(formatDateTime("2026-12-05T06:00:00+01:00", "en", "Europe/Rome"), "Dec 5, 2026, 6:00 AM");
  assert.equal(formatDateTime("2026-12-05T06:00:00+01:00", "it", "Europe/Rome"), "5 dic 2026, 06:00");
  assert.equal(formatDateTime(null, "en"), "");
  const hass = { locale: { time_zone: "server" }, config: { time_zone: "Europe/Rome" } };
  assert.equal(profileTimeZone(hass), "Europe/Rome");
  assert.equal(profileTimeZone({ ...hass, locale: { time_zone: "local" } }), undefined);
  assert.equal(ranges([]), "");

  assert.equal(clockText(null, en), en.clockUnknown);
  assert.equal(clockText({ offset_s: 0.4, verdict: "right" }, en), "In step with Home Assistant");
  assert.equal(
    clockText({ offset_s: 754, verdict: "behind" }, en),
    "About 13 min behind Home Assistant",
  );
  assert.equal(offsetText(42.4, en), "42 s");
  assert.equal(offsetText(-3780, en), "1 h 03 min");
  assert.equal(offsetText(2031746.4, en), "23 d 12 h");
  assert.equal(offsetText(2031746.4, it), "23 g 12 h");
  assert.equal(
    clockText({ offset_s: -120, verdict: "unknown" }, it),
    "Circa 2 min avanti rispetto a Home Assistant (non ancora certo)",
  );

  const polling = DEMO.panels[0].integration.polling;
  assert.equal(
    pollingText(polling, en),
    "Zones 1 s · areas 2 s · inclusion 30 s · events 10 s · faults 1 min · thermostats 1 min",
  );
  assert.equal(pollingText({ ...polling, turned_off: true }, en), en.pollingOff);
  assert.equal(
    pollingText({ ...polling, slow_polling: true, slow_interval: 30 }, it),
    "Modalità aggiornamento lento: ogni 30 s",
  );
});

// ------------------------------------------------------------- overview

test("the overview of the demo panel", () => {
  const [panel, code, general, integration] = overviewCards(demo(), en, "en");
  assert.equal(row(panel, "Model"), "SmartLiving 1050");
  assert.equal(row(panel, "Firmware"), "6.07");
  assert.equal(row(panel, "Board"), "SmartLAN/SI");
  assert.equal(
    row(panel, "On the panel"),
    "5 areas · 13 zones · 6 scenarios · 3 outputs + O1-O3",
  );
  assert.equal(
    row(panel, "Imported"),
    "5 areas · 13 zones · 6 scenarios · 3 outputs · 1 thermostat",
  );
  assert.match(row(panel, "Event log"), /^1000 events on the panel · \d+ kept in Home Assistant$/);

  assert.equal(row(code, "Code"), "1 · Master");
  assert.equal(row(code, "Type"), "Standard");
  assert.equal(
    row(code, "Areas"),
    "Ground floor, First floor, Garage, Garden, Office",
  );
  assert.equal(row(code, "Outputs"), "Garden lights, Gate, Porch light");
  assert.equal(row(code, "Timer"), "Not tied to a timer");
  assert.deepEqual(row(code, "Options"), [{ text: "Remote access off" }]);

  assert.equal(row(general, "Arming with zones not ready"), en.armingAllowed);
  assert.equal(row(general, "Output fault means"), "Output fault");

  assert.equal(row(integration, "Configuration check"), en.checkNotRun);
  assert.equal(row(integration, "Panel clock"), en.clockUnknown);
  assert.equal(row(integration, "Repairs"), "None open");
  assert.notEqual(row(integration, "Next check"), en.noCheckPlanned);
});

test("the overview in Italian, with a check, a repair and no user code", () => {
  const panel = demo();
  panel.user_code = null;
  panel.panel.supported = false;
  panel.general_options = {
    refuses_arming_with_zones_not_ready: true,
    output_fault_is_dirty_detector: null,
  };
  panel.integration.configuration_check = {
    time: "2026-12-05T06:00:00+01:00",
    trigger: "weekly",
    result: "changed",
    changed: ["names", "zones"],
  };
  panel.integration.next_check = null;
  panel.integration.repairs = [{ issue: "configuration_changed", created: "x" }];
  const [info, code, general, integration] = overviewCards(panel, it, "it");
  assert.equal(
    row(info, "Modello"),
    "SmartLiving 1050 (letta con la struttura di un altro modello)",
  );
  assert.equal(code.rows.length, 0);
  assert.equal(code.note, it.userCodeUnknown);
  assert.equal(row(general, "Inserimento con zone non pronte"), "Rifiutato dalla centrale");
  assert.equal(row(general, "Il guasto uscita indica"), "Non noto");
  const [result, details] = row(integration, "Controllo della configurazione");
  assert.deepEqual(result, { text: "Cambiata", tone: "warn" });
  assert.match(details, /settimanale · nomi, zone$/);
  assert.equal(row(integration, "Prossimo controllo"), "Nessuno previsto");
  assert.deepEqual(row(integration, "Riparazioni"), [
    { text: "Configurazione cambiata", tone: "warn" },
  ]);
});

// ------------------------------------------------------------------ tabs

test("the areas", () => {
  const rows = areaRows(demo(), en);
  assert.deepEqual(
    rows.map((r) => [r.number, r.name, r.zones]),
    [
      [1, "Ground floor", "6 zones"],
      [2, "First floor", "3 zones"],
      [3, "Garage", "2 zones"],
      [4, "Garden", "1 zone"],
      [5, "Office", "1 zone"],
    ],
  );
  assert.equal(rows[0].entity, "select.home_area_1_arming_mode");
  for (const r of rows) {
    for (const option of r.options) assert.ok(!option.includes("_"), option);
  }
  const it3 = areaRows(demo(), it)[2];
  assert.equal(it3.zones, "2 zone");
});

test("the zones, their filter and the details of a row", () => {
  const panel = demo();
  const filters = zoneFilters(panel, en);
  assert.deepEqual(
    filters.map((f) => f.label),
    ["All", "Ground floor", "First floor", "Garage", "Garden", "Office"],
  );
  assert.equal(zoneRows(panel, en).length, 13);
  const firstFloor = zoneRows(panel, en, 2);
  assert.deepEqual(
    firstFloor.map((z) => [z.number, z.where]),
    [
      [5, "Bedroom expander"],
      [6, "Bedroom expander"],
      [7, "Bedroom expander"],
    ],
  );
  const front = zoneRows(panel, en)[0];
  assert.deepEqual(
    [front.name, front.area, front.type, front.balancing, front.sensor, front.where],
    ["Front door", "Ground floor", "Delayed", "NC", "Generic", "Panel board"],
  );
  const details = Object.fromEntries(front.details);
  assert.equal(details["Alarm cycles"], 3);
  assert.equal(details["Alarm pulse"], "75 ms");
  assert.equal(details.Pulses, "1 in 30 s");
  assert.equal(details["Bypass switch"], "Yes");
  assert.equal(details["Shown as"], "Opening");
  assert.equal(details.Terminal, "T1");

  const shock = Object.fromEntries(zoneRows(panel, en, 2)[2].details);
  assert.equal(shock["Shock sensitivity"], "5");
  assert.equal(shock["Alarm pulse"], undefined);
  const second = zoneRows(panel, it).find((z) => z.number === 54);
  assert.equal(Object.fromEntries(second.details).Terminale, "T4 (seconda zona)");
  assert.equal(Object.fromEntries(second.details).Importata, "Sì");
  const garage = zoneRows(panel, it, 3)[0];
  assert.equal(garage.where, "Garage keypad");
});

test("zones without an area, and a zone the integration cannot decode", () => {
  const panel = demo();
  panel.zones.push({
    number: 40,
    label: "",
    areas: [],
    imported: true,
    entity: null,
    shown_as: null,
    bypass: { entity: null, reason: "no_slot" },
  });
  const filters = zoneFilters(panel, en);
  assert.deepEqual(filters.at(-1), { key: 0, label: "No area" });
  const [lone] = zoneRows(panel, en, 0);
  assert.equal(lone.name, "Zone 40");
  assert.equal(lone.type, "—");
  assert.equal(Object.fromEntries(lone.details)["Bypass switch"], "No (terminal not wired)");
});

test("the scenarios", () => {
  const { columns, rows } = scenarioTable(demo(), en);
  assert.deepEqual(
    columns.map((c) => c.label),
    ["Ground floor", "First floor", "Garage", "Garden", "Office"],
  );
  const night = rows.find((r) => r.name === "Night");
  assert.deepEqual(
    night.cells.map((c) => c.text),
    ["Partial", "Disarm", "Away", "Away", "—"],
  );
  assert.deepEqual(
    night.cells.map((c) => c.on),
    [true, false, true, true, false],
  );
  assert.equal(rows[0].homeAssistant, "Button · Arm away");
  assert.equal(rows[0].output, "—");
  assert.equal(night.output, "Porch light");
  assert.equal(rows[0].entity, "button.home_scenario_0");

  const panel = demo();
  panel.scenarios[3].output = { kind: "terminal", number: 22, label: "Gate" };
  panel.scenarios[4].output = { kind: "fixed", number: 52, label: "" };
  panel.scenarios[5].output = { kind: "siren", number: null, label: "" };
  panel.scenarios[5].no_button = "user_code";
  const changed = scenarioTable(panel, it).rows;
  assert.equal(changed[3].output, "Gate");
  assert.equal(changed[4].output, "O2");
  assert.equal(changed[5].output, "Sirena");
  assert.match(changed[5].homeAssistant, /^Senza pulsante/);
});

test("the outputs", () => {
  const rows = outputRows(demo(), en);
  assert.deepEqual(
    rows.map((r) => [r.number, r.name, r.kind, r.homeAutomation, r.maySwitch]),
    [
      ["T21", "Garden lights", "On/off", "Yes", "Yes"],
      ["T22", "Gate", "Monostable, 3 s", "Yes", "Yes"],
      ["T23", "Porch light", "Dimmer", "Yes", "Yes"],
      ["O1", "O1", "On/off", "No", "No"],
      ["O2", "O2", "On/off", "No", "No"],
      ["O3", "O3", "On/off", "No", "No"],
    ],
  );
  assert.equal(rows[2].entity, "light.home_porch_light");
  assert.equal(outputRows(demo(), it)[1].kind, "Monostabile, 3 s");
});

test("the devices", () => {
  const cards = Object.fromEntries(deviceCards(demo(), en).map((c) => [c.key, c]));
  assert.deepEqual(
    cards.keypads.items.map((i) => [i.name, i.detail, i.entity]),
    [
      ["Hall keypad", "Thermostat imported", "climate.home_thermostat_1"],
      ["Garage keypad", "Enabled · Zones 8", null],
    ],
  );
  assert.deepEqual(cards.expanders.items, [
    { name: "Bedroom expander", detail: "Zones 5-7 · Outputs T23" },
  ]);
  assert.deepEqual(cards.timers.items, [
    { name: "Evening timer", detail: "Arms and disarms Garden" },
  ]);
  assert.deepEqual(cards.phone_numbers.items, []);
  assert.deepEqual(
    cards.modules.items.map((i) => i.detail),
    ["Not enrolled", "Not enrolled"],
  );
  const italian = Object.fromEntries(deviceCards(demo(), it).map((c) => [c.key, c]));
  assert.equal(italian.keys.title, "Chiavi");
});

test("empty sections, and devices not known", () => {
  const panel = demo({ areas: [], zones: [], scenarios: [], outputs: [] });
  panel.devices = {
    known: false,
    keypads: [],
    readers: [],
    keys: [],
    expanders: [],
    sirens: [],
    timers: [],
    phone_numbers: [{ number: 12, label: "Cloud" }],
    modules: { gsm: null, power: null },
  };
  assert.deepEqual(areaRows(panel, en), []);
  assert.deepEqual(zoneRows(panel, en), []);
  assert.deepEqual(zoneFilters(panel, en), [{ key: null, label: "All" }]);
  assert.deepEqual(scenarioTable(panel, en), { columns: [], rows: [] });
  assert.deepEqual(outputRows(panel, en), []);
  const cards = Object.fromEntries(deviceCards(panel, en).map((c) => [c.key, c]));
  assert.equal(cards.keypads.note, en.devicesUnknown);
  assert.equal(cards.keys.note, undefined);
  assert.deepEqual(cards.phone_numbers.items, [
    { name: "Cloud", detail: "Number 12 · name only" },
  ]);
  assert.deepEqual(
    cards.modules.items.map((i) => i.detail),
    ["Not known", "Not known"],
  );
});

test("the Now column follows the entity's state", () => {
  const hass = {
    states: {
      "binary_sensor.home_zone_1": { state: "on" },
      "binary_sensor.home_zone_2": { state: "off" },
    },
  };
  assert.deepEqual(nowState(hass, "binary_sensor.home_zone_1"), { text: "on", active: true });
  assert.deepEqual(nowState(hass, "binary_sensor.missing"), { text: "—", active: false });
  assert.deepEqual(nowState(hass, null), { text: "—", active: false });
  hass.formatEntityState = (state) => (state.state === "on" ? "Open" : "Closed");
  assert.deepEqual(nowState(hass, "binary_sensor.home_zone_2"), {
    text: "Closed",
    active: false,
  });
});
