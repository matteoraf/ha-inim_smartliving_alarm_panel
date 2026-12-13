// The alarm cards' model: what the cards and the confirmation show and
// send, with panels like the dashboard command gives. Run with Node's own
// test runner: node --test

import assert from "node:assert/strict";
import { test } from "node:test";

import {
  areaMode,
  areaStateText,
  bypassedZones,
  checkConfig,
  checkMessage,
  choosePanel,
  commandMessage,
  confirmation,
  dayLabel,
  DIALOG_STYLE,
  errorText,
  eventDays,
  eventDetails,
  filteredEvents,
  isRestricted,
  lastChangedText,
  needsCode,
  notReadyAway,
  PAGE_SIZES,
  pageOf,
  pageRangeText,
  pageSize,
  scenarioMark,
  scenarioSummary,
  sendsCommand,
  serviceCall,
  technicalSection,
  texts,
  timeOptions,
  TWO_COLUMNS_FROM,
  zoneColumnRows,
  zoneInArmedArea,
  zoneLastChanged,
  zoneStatus,
  zonesOfCard,
} from "../../custom_components/inim_smartliving_alarm/frontend/inim-smartliving-cards.js";

const en = texts("en");
const it = texts("it");

// The demo panel as the dashboard command gives it (what the cards use)
function demoPanel() {
  const area = (number, label) => ({
    number,
    label,
    select: `select.home_area_${number}_arming_mode`,
    switch: `switch.home_area_${number}`,
    alarm: `binary_sensor.home_area_${number}_alarm`,
    tamper: `binary_sensor.home_area_${number}_tamper`,
    alarm_memory: `binary_sensor.home_area_${number}_triggered`,
    operable: true,
  });
  const zone = (number, label) => ({
    number,
    label,
    sensor: `binary_sensor.home_zone_${number}`,
    included: `switch.home_zone_${number}`,
    tamper: `binary_sensor.home_zone_${number}_tamper`,
    alarm_memory: `binary_sensor.home_zone_${number}_triggered`,
  });
  const facts = (label, areas, extra = {}) => ({
    label,
    areas,
    delayed: false,
    unbypassable: false,
    operable: true,
    ...extra,
  });
  return {
    entry_id: "entry1",
    device_id: "device1",
    title: "Home",
    event_log: "sensor.home_event_log",
    commands: { stop_sirens: "button.home_stop_sirens", clear_call_queue: "button.home_clear_call_queue" },
    scenarios: [
      { number: 1, label: "Away", active: "binary_sensor.home_scenario_0_active", actions: { 1: "total", 2: "total", 3: "total", 6: "keep" } },
      { number: 2, label: "Night", active: "binary_sensor.home_scenario_1_active", actions: { 1: "partial", 2: "disarm", 3: "total" } },
      { number: 3, label: "Disarm", active: null, actions: { 1: "disarm", 2: "disarm", 3: "disarm" } },
      { number: 4, label: "", active: null, actions: { 3: "instant" } },
    ],
    areas: [area(1, "Ground floor"), area(2, "First floor"), { ...area(3, ""), select: null }],
    zone_groups: [
      { area: 1, label: "Ground floor", zones: [zone(1, "Front door"), zone(3, "Kitchen window"), zone(12, "Kitchen smoke")] },
      { area: 2, label: "First floor", zones: [zone(7, "Bathroom window"), zone(20, "Landing")] },
    ],
    zones: {
      1: facts("Front door", [1], { delayed: true }),
      3: facts("Kitchen window", [1]),
      7: facts("Bathroom window", [2]),
      8: facts("Garage door", [3], { delayed: true }),
      12: facts("Kitchen smoke", [1], { unbypassable: true }),
      20: facts("Landing", [1, 2]),
      33: facts("", [9], { operable: false }),
    },
    event_groups: { 0: "alarms", 5: "bypass", 9: "arming", 12: "arming", 31: "access", 40: "faults", 3: "alarms" },
  };
}

// ------------------------------------------------------------ the confirmation

const arm = (modes) => ({ kind: "areas", modes, now: {} });

test("arming with every zone ready: one Arm button", () => {
  const panel = demoPanel();
  const model = confirmation(arm({ 1: "total" }), panel, en, { zones: [] });
  assert.equal(model.title, "Arm Ground floor in away mode?");
  assert.equal(model.lead, "Every zone is ready.");
  assert.deepEqual(model.zones, []);
  assert.deepEqual(model.buttons.map((button) => [button.id, button.label]), [
    ["cancel", "Cancel"],
    ["ok", "Arm"],
  ]);
});

test("while the panel is asked: no zones yet, the command waits", () => {
  const model = confirmation(arm({ 1: "total" }), demoPanel(), en, { zones: undefined });
  assert.equal(model.checking, true);
  assert.equal(model.note, "Asking the panel…");
  assert.equal(model.buttons[1].disabled, true);
});

test("zones not ready: what Arm with bypass does to each", () => {
  const panel = demoPanel();
  const model = confirmation(arm({ 1: "total", 2: "total" }), panel, en, {
    zones: [1, 3, 7],
    zoneState: (number) => (number === 1 ? "Open" : "Open"),
  });
  assert.equal(model.title, "Send to 2 areas?");
  assert.equal(model.lead, "Ground floor away · First floor away");
  assert.deepEqual(
    model.zones.map((zone) => [zone.name, zone.area, zone.fate, zone.text]),
    [
      ["Front door", "Ground floor", "delayed", "Delayed zone: not bypassed; close it before the exit time ends"],
      ["Kitchen window", "Ground floor", "bypass", "Arm with bypass bypasses it"],
      ["Bathroom window", "First floor", "bypass", "Arm with bypass bypasses it"],
    ]
  );
  assert.equal(
    model.note,
    "Arm with bypass bypasses Kitchen window and Bathroom window, then arms. Home Assistant includes them again when their area is disarmed, wherever it's disarmed."
  );
  assert.deepEqual(
    model.buttons.map((button) => [button.id, button.label, Boolean(button.disabled)]),
    [
      ["cancel", "Cancel", false],
      ["force", "Arm anyway", false],
      ["bypass", "Arm with bypass", false],
    ]
  );
});

test("one zone to bypass: the note speaks of it", () => {
  const model = confirmation(arm({ 1: "total" }), demoPanel(), en, { zones: [3] });
  assert.match(model.note, /includes it again when its area is disarmed/);
});

test("Arm with bypass unavailable: a zone that can't be bypassed or is outside the code", () => {
  const panel = demoPanel();
  for (const [zones, note, fate] of [
    [[3, 12], "Arm with bypass is not available: Kitchen smoke can't be bypassed. Close it, or arm anyway.", "unbypassable"],
    [[33], "Arm with bypass is not available: Zone 33 can't be bypassed. Close it, or arm anyway.", "notInCode"],
  ]) {
    const model = confirmation(arm({ 1: "total" }), panel, en, { zones });
    assert.equal(model.note, note);
    assert.equal(model.zones.at(-1).fate, fate);
    assert.equal(model.buttons.find((button) => button.id === "bypass").disabled, true);
    assert.equal(Boolean(model.buttons.find((button) => button.id === "force").disabled), false);
  }
  assert.equal(
    confirmation(arm({ 1: "total" }), panel, en, { zones: [33] }).zones[0].text,
    "Not in your user code's areas"
  );
});

test("only delayed zones: nothing to bypass", () => {
  const model = confirmation(arm({ 1: "total" }), demoPanel(), en, { zones: [1] });
  assert.equal(model.note, "Only delayed zones are not ready: there is nothing to bypass.");
  assert.equal(model.buttons.at(-1).disabled, true);
});

test("instant arming with a delayed zone open: it blocks, Arm with bypass is off", () => {
  const panel = demoPanel();
  const model = confirmation(arm({ 1: "instant", 2: "total" }), panel, en, { zones: [1, 7] });
  assert.deepEqual(model.zones.map((zone) => zone.fate), ["blocksInstant", "bypass"]);
  assert.equal(model.zones[0].text, "Delayed zone: blocks instant arming");
  assert.equal(model.note, "Front door blocks instant arming: close it, or arm anyway.");
  assert.equal(model.buttons.at(-1).disabled, true);
  // Instant in another area: the delayed zone is only left alone
  const other = confirmation(arm({ 1: "total", 2: "instant" }), panel, en, { zones: [1, 7] });
  assert.equal(other.zones[0].fate, "delayed");
  assert.equal(other.buttons.at(-1).disabled, false);
});

test("a scenario: Activate, with what it does; instant from its modes", () => {
  const panel = demoPanel();
  const night = { kind: "scenario", scenario: panel.scenarios[1] };
  const ready = confirmation(night, panel, en, { zones: [] });
  assert.equal(ready.title, "Activate Night?");
  assert.equal(
    ready.lead,
    "Runs the scenario: Ground floor partial · First floor disarmed · Area 3 away · Every zone is ready."
  );
  assert.equal(ready.buttons[1].label, "Activate");
  const garage = { kind: "scenario", scenario: panel.scenarios[3] };
  const blocked = confirmation(garage, panel, en, { zones: [8] });
  assert.equal(blocked.title, "Activate Scenario 4?");
  assert.equal(blocked.zones[0].fate, "blocksInstant");
});

test("disarming: no check, Disarm", () => {
  const panel = demoPanel();
  const request = { kind: "areas", modes: { 2: "disarm" }, now: { 2: "total" } };
  assert.equal(checkMessage(request, "entry1"), null);
  const model = confirmation(request, panel, en, { zones: null });
  assert.equal(model.title, "Disarm First floor?");
  assert.equal(model.lead, "First floor is armed · away now.");
  assert.deepEqual(model.buttons.map((button) => button.label), ["Cancel", "Disarm"]);
  const scenario = { kind: "scenario", scenario: panel.scenarios[2] };
  assert.equal(checkMessage(scenario, "entry1"), null);
  assert.equal(confirmation(scenario, panel, en, { zones: null }).title, "Disarm every area?");
});

test("the check fails: said so, and the command can still be sent", () => {
  const model = confirmation(arm({ 1: "total" }), demoPanel(), en, { zones: [], error: "timeout" });
  assert.match(model.error, /did not answer the check: timeout/);
  assert.equal(model.buttons[1].disabled, undefined);
});

test("sirens and calls: asked with the dashboard's texts", () => {
  const panel = demoPanel();
  const sirens = confirmation({ kind: "sirens", entity: "button.home_stop_sirens" }, panel, en);
  assert.equal(sirens.title, "Stop the sirens and reset the alarms?");
  assert.deepEqual(sirens.buttons.map((button) => button.label), ["Cancel", "Stop sirens"]);
  const calls = confirmation({ kind: "calls", entity: "button.home_clear_call_queue" }, panel, it);
  assert.equal(calls.title, "Cancellare le chiamate che la centrale deve ancora fare?");
  assert.deepEqual(calls.buttons.map((button) => button.label), ["Annulla", "Cancella"]);
});

test("Italian confirmation", () => {
  const panel = demoPanel();
  const model = confirmation(arm({ 1: "total" }), panel, it, { zones: [1, 3] });
  assert.equal(model.title, "Inserire Ground floor in modalità totale?");
  assert.deepEqual(model.buttons.map((button) => button.label), [
    "Annulla",
    "Inserisci comunque",
    "Inserisci con esclusione",
  ]);
  assert.equal(model.zones[0].text, "Zona ritardata: non esclusa; chiudila prima che finisca il tempo di uscita");
  assert.equal(
    model.note,
    "Inserisci con esclusione esclude Kitchen window, poi inserisce. Home Assistant la reinclude quando la sua area viene disinserita, ovunque venga disinserita."
  );
  const blocked = confirmation(arm({ 1: "instant" }), panel, it, { zones: [1] });
  assert.equal(blocked.note, "Front door blocca l'inserimento immediato: chiudila, o inserisci comunque.");
});

test("what is checked and sent", () => {
  const panel = demoPanel();
  assert.deepEqual(checkMessage(arm({ 1: "partial", 3: "disarm" }), "entry1"), {
    type: "inim_smartliving_alarm/readiness/check",
    entry_id: "entry1",
    area_modes: { 1: "partial", 3: "disarm" },
  });
  const scenario = { kind: "scenario", scenario: panel.scenarios[0] };
  assert.deepEqual(checkMessage(scenario, "entry1"), {
    type: "inim_smartliving_alarm/readiness/check",
    entry_id: "entry1",
    scenario: 1,
  });
  assert.deepEqual(serviceCall(arm({ 1: "partial", 3: "disarm" }), "ok", "entry1"), {
    domain: "inim_smartliving_alarm",
    service: "arm_area",
    data: { config_entry_id: "entry1", area_modes: { 1: "partial", 3: "disarm" } },
  });
  assert.equal(serviceCall(arm({ 1: "total" }), "force", "entry1").data.force, true);
  assert.equal(serviceCall(scenario, "bypass", "entry1").data.bypass_not_ready, true);
  assert.deepEqual(serviceCall(scenario, "ok", "entry1"), {
    domain: "inim_smartliving_alarm",
    service: "activate_scenario",
    data: { config_entry_id: "entry1", scenario: 1 },
  });
  assert.deepEqual(serviceCall({ kind: "sirens", entity: "button.home_stop_sirens" }, "ok", "entry1"), {
    domain: "button",
    service: "press",
    data: { entity_id: "button.home_stop_sirens" },
  });
});

// ------------------------------------------------- restricted users' code

// The demo panel for a restricted viewer: the dashboard reply's code, and
// what each scenario does
function restrictedPanel(code = { format: "number", arm: false }) {
  const panel = demoPanel();
  panel.code = code;
  const guards = [["arm"], ["arm", "disarm"], ["disarm"], ["arm", "output"]];
  panel.scenarios = panel.scenarios.map((scenario, index) => ({ ...scenario, guards: guards[index] }));
  return panel;
}

test("the code: only a restricted viewer types it, for what needs it", () => {
  const scenario = (panel, index) => ({ kind: "scenario", scenario: panel.scenarios[index] });
  const others = demoPanel();
  assert.equal(isRestricted(others), false);
  for (const request of [arm({ 1: "disarm" }), arm({ 1: "total" }), { kind: "sirens" }, scenario(others, 2)]) {
    assert.equal(needsCode(request, others), false);
  }
  const panel = restrictedPanel();
  assert.equal(isRestricted(panel), true);
  // Before disarming
  assert.equal(needsCode(arm({ 1: "disarm" }), panel), true);
  assert.equal(needsCode(arm({ 1: "total", 2: "disarm" }), panel), true);
  assert.equal(needsCode(arm({ 1: "total" }), panel), false);
  assert.equal(needsCode(scenario(panel, 0), panel), false);
  assert.equal(needsCode(scenario(panel, 1), panel), true); // arms and disarms
  assert.equal(needsCode(scenario(panel, 3), panel), true); // switches an output
  assert.equal(needsCode({ kind: "sirens" }, panel), true);
  assert.equal(needsCode({ kind: "bypass", zone: 3 }, panel), true);
  assert.equal(needsCode({ kind: "calls" }, panel), false);
  // A scenario the reply says nothing about may do anything
  assert.equal(needsCode({ kind: "scenario", scenario: demoPanel().scenarios[0] }, panel), true);
  // Before disarming and arming
  const both = restrictedPanel({ format: "text", arm: true });
  assert.equal(needsCode(arm({ 1: "total" }), both), true);
  assert.equal(needsCode(scenario(both, 0), both), true);
});

test("the confirmation with a code: its keypad, the buttons wait for it", () => {
  const panel = restrictedPanel();
  const model = confirmation(arm({ 1: "disarm" }), panel, en, { zones: null });
  assert.equal(model.code, "number");
  assert.equal(confirmation(arm({ 1: "total" }), panel, en, { zones: [] }).code, "");
  assert.equal(confirmation(arm({ 1: "disarm" }), restrictedPanel({ format: "text", arm: false }), en).code, "text");
  assert.equal(confirmation(arm({ 1: "disarm" }), demoPanel(), en).code, "");
  const sirens = confirmation({ kind: "sirens", entity: "button.home_stop_sirens" }, panel, en);
  assert.equal(sirens.code, "number");
  assert.equal(sirens.title, en.confirmStopSirens);
});

test("bypassing a zone of an armed area: asked, for a restricted viewer", () => {
  const panel = restrictedPanel();
  const states = {
    "select.home_area_1_arming_mode": { state: "armed_total" },
    "select.home_area_2_arming_mode": { state: "disarmed" },
    "switch.home_area_3": off,
  };
  assert.equal(zoneInArmedArea(panel, 3, states), true); // area 1
  assert.equal(zoneInArmedArea(panel, 7, states), false); // area 2
  assert.equal(zoneInArmedArea(panel, 20, states), true); // areas 1 and 2
  assert.equal(zoneInArmedArea(panel, 8, states), false); // area 3, from its switch
  assert.equal(zoneInArmedArea(panel, 33, states), true); // area 9: not known
  assert.equal(zoneInArmedArea(panel, 3, {}), true); // modes not known
  const model = confirmation({ kind: "bypass", zone: 3 }, panel, en);
  assert.equal(model.title, "Bypass Kitchen window?");
  assert.equal(model.lead, en.bypassLead);
  assert.deepEqual(model.buttons.map((button) => button.id), ["cancel", "ok"]);
  assert.equal(model.code, "number");
  assert.equal(confirmation({ kind: "bypass", zone: 3 }, panel, it).title, "Escludere Kitchen window?");
});

test("a restricted viewer's commands: the command message, with the code", () => {
  const panel = restrictedPanel();
  const scenario = { kind: "scenario", scenario: panel.scenarios[1] };
  assert.equal(sendsCommand(scenario, panel), true);
  assert.equal(sendsCommand({ kind: "calls" }, panel), false);
  assert.equal(sendsCommand(scenario, demoPanel()), false);
  const type = "inim_smartliving_alarm/command";
  assert.deepEqual(commandMessage(arm({ 1: "disarm" }), "ok", "entry1", "1234"), {
    type,
    entry_id: "entry1",
    code: "1234",
    area_modes: { 1: "disarm" },
  });
  assert.deepEqual(commandMessage(arm({ 1: "total" }), "bypass", "entry1", ""), {
    type,
    entry_id: "entry1",
    bypass_not_ready: true,
    area_modes: { 1: "total" },
  });
  assert.deepEqual(commandMessage(scenario, "force", "entry1", "1234"), {
    type,
    entry_id: "entry1",
    code: "1234",
    force: true,
    scenario: 2,
  });
  assert.deepEqual(commandMessage({ kind: "sirens" }, "ok", "entry1", "1234"), {
    type,
    entry_id: "entry1",
    code: "1234",
    stop_sirens: true,
  });
  assert.deepEqual(commandMessage({ kind: "bypass", zone: "7" }, "ok", "entry1", "1234"), {
    type,
    entry_id: "entry1",
    code: "1234",
    bypass_zone: 7,
  });
  assert.equal(commandMessage({ kind: "calls" }, "ok", "entry1", ""), null);
});

test("the code errors in the card's language; others as sent", () => {
  assert.equal(errorText({ translation_key: "wrong_code", message: "Area: wrong code." }, en), "Wrong code");
  assert.equal(errorText({ translation_key: "wrong_code" }, it), "Codice errato");
  assert.equal(errorText({ translation_key: "code_required" }, en), en.enterCode);
  assert.equal(
    errorText({ translation_key: "too_many_wrong_codes", translation_placeholders: { seconds: "60" } }, it),
    "Troppi codici errati, riprova tra 60 s"
  );
  assert.equal(errorText({ translation_key: "refused_open_zones", message: "Refused" }, en), "Refused");
  assert.equal(errorText(new Error("Lost"), en), "Lost");
});

// ------------------------------------------------------------ the panel card

const on = { state: "on" };
const off = { state: "off" };

test("scenario marks: active, not ready with the zones named, or none", () => {
  const panel = demoPanel();
  const readiness = { scenarios: { 1: [3, 7], 2: [] }, areas: {}, reinclude: [] };
  const states = { "binary_sensor.home_scenario_0_active": off, "binary_sensor.home_scenario_1_active": on };
  assert.deepEqual(scenarioMark(panel, panel.scenarios[0], readiness, states, en), {
    active: false,
    notReady: true,
    zones: "Not ready: Kitchen window and Bathroom window",
  });
  assert.deepEqual(scenarioMark(panel, panel.scenarios[1], readiness, states, en), {
    active: true,
    notReady: false,
    zones: "",
  });
  assert.equal(scenarioMark(panel, panel.scenarios[2], readiness, states, en).notReady, false);
  assert.equal(scenarioMark(panel, panel.scenarios[0], undefined, states, en).notReady, false);
});

test("what a scenario does, per area", () => {
  const panel = demoPanel();
  assert.equal(scenarioSummary(panel, panel.scenarios[0], en), "Every area away");
  assert.equal(scenarioSummary(panel, panel.scenarios[0], it), "Ogni area totale");
  assert.equal(
    scenarioSummary(panel, panel.scenarios[1], en),
    "Ground floor partial · First floor disarmed · Area 3 away"
  );
  assert.equal(scenarioSummary(panel, panel.scenarios[3], en), "Area 3 instant");
});

test("zones not ready to arm away: once each, with their areas", () => {
  const panel = demoPanel();
  const readiness = { areas: { 1: [20, 3], 2: [20] }, scenarios: {} };
  assert.deepEqual(notReadyAway(panel, readiness, en), [
    { number: 3, name: "Kitchen window", areas: ["Ground floor"] },
    { number: 20, name: "Landing", areas: ["Ground floor", "First floor"] },
  ]);
});

test("bypassed zones: switches off and zones to include again on disarm", () => {
  const panel = demoPanel();
  const states = { "switch.home_zone_3": off, "switch.home_zone_7": on, "switch.home_zone_1": on };
  const readiness = { reinclude: [{ zone: 7, refused: false }, { zone: 8, refused: true }] };
  assert.deepEqual(bypassedZones(panel, states, readiness, en), [
    { number: 3, name: "Kitchen window", area: "Ground floor", switch: "switch.home_zone_3", reinclude: false, refused: false },
    { number: 7, name: "Bathroom window", area: "First floor", switch: "switch.home_zone_7", reinclude: true, refused: false },
    { number: 8, name: "Garage door", area: "Area 3", switch: null, reinclude: true, refused: true },
  ]);
  assert.deepEqual(bypassedZones(panel, {}, undefined, en), []);
});

// ------------------------------------------------------- areas and zones

test("an area's mode from its select, else its switch", () => {
  const [first, , third] = demoPanel().areas;
  assert.equal(areaMode(first, { "select.home_area_1_arming_mode": { state: "armed_partial" } }), "partial");
  assert.equal(areaMode(first, { "select.home_area_1_arming_mode": { state: "unavailable" } }), null);
  assert.equal(areaMode(third, { "switch.home_area_3": on }), "armed");
  assert.equal(areaMode(third, { "switch.home_area_3": off }), "disarm");
  assert.equal(areaStateText("partial", en), "Armed · Partial");
  assert.equal(areaStateText("armed", it), "Inserita");
  assert.equal(areaStateText("disarm", it), "Disinserita");
  assert.equal(areaStateText(null, en), "Unavailable");
});

test("a zones card's zones: by number, or every listed zone of an area", () => {
  const panel = demoPanel();
  assert.deepEqual(zonesOfCard(panel, { area: 1 }).map((zone) => zone.number), [1, 3, 12, 20]);
  assert.deepEqual(zonesOfCard(panel, { area: 2 }).map((zone) => zone.number), [7, 20]);
  assert.deepEqual(zonesOfCard(panel, { zones: [7, 99, 1] }).map((zone) => zone.number), [7, 1]);
});

test("two columns of zones: top to bottom, then the second column", () => {
  // The first column takes the extra zone of an odd count
  assert.deepEqual([1, 2, 3, 5, 6, 13].map(zoneColumnRows), [1, 1, 2, 3, 3, 7]);
  assert.equal(zoneColumnRows(0), 1);
  // Two rows of zones need about 600 px of the card's own width
  assert.equal(TWO_COLUMNS_FROM, 600);
});

test("a zone's state: open in the warning colour, tamper and alarm memory in the error colour", () => {
  const [zone] = demoPanel().zone_groups[0].zones;
  const format = (stateObj) => (stateObj.state === "on" ? "Open" : "Closed");
  const states = (status, extra = {}) => ({
    "binary_sensor.home_zone_1": { state: status === "alarmed" ? "on" : "off", attributes: { status_text: status } },
    "switch.home_zone_1": on,
    ...extra,
  });
  assert.deepEqual(zoneStatus(zone, states("clear"), en, format), { tone: "", text: "Closed", open: false, bypassed: false });
  assert.deepEqual(zoneStatus(zone, states("alarmed", { "switch.home_zone_1": off }), en, format), {
    tone: "warn",
    text: "Open · bypassed",
    open: true,
    bypassed: true,
  });
  assert.equal(zoneStatus(zone, states("tamper"), en, format).tone, "bad");
  assert.equal(zoneStatus(zone, states("tamper"), en, format).text, "Tamper");
  assert.equal(zoneStatus(zone, states("short"), it, format).text, "Cortocircuito");
  const memory = zoneStatus(zone, states("clear", { "binary_sensor.home_zone_1_triggered": on }), en, format);
  assert.deepEqual([memory.tone, memory.text], ["bad", "Closed · alarm memory"]);
});

// ------------------------------------------------------------------- time

const ROME = { language: "en-GB", timeZone: "Europe/Rome", hour12: false };
const NOW = new Date("2026-12-05T10:00:00Z"); // 11:00 in Rome

test("last changed: today, yesterday, older, in Home Assistant's time zone", () => {
  const at = (iso) => lastChangedText(new Date(iso), NOW, ROME, en);
  assert.equal(at("2026-12-05T08:02:00Z"), "Changed 09:02");
  assert.equal(at("2026-12-04T17:02:00Z"), "Changed yesterday 18:02");
  assert.equal(at("2026-12-03T17:02:00Z"), "Changed 3 Dec 18:02");
  assert.equal(at("2025-12-03T17:02:00Z"), "Changed 3 Dec 2025 18:02");
  // Just before midnight UTC is already the next day in Rome
  assert.equal(at("2026-12-04T23:30:00Z"), "Changed 00:30");
  assert.equal(lastChangedText(null, NOW, ROME, en), "");
  const italian = { language: "it", timeZone: "Europe/Rome", hour12: false };
  assert.equal(lastChangedText(new Date("2026-12-04T17:02:00Z"), NOW, italian, it), "Cambiata ieri alle 18:02");
});

test("the zone's last change is the latest of its sensor and tamper", () => {
  const [zone] = demoPanel().zone_groups[0].zones;
  const states = {
    "binary_sensor.home_zone_1": { state: "off", last_changed: "2026-12-05T08:00:00Z" },
    "binary_sensor.home_zone_1_tamper": { state: "off", last_changed: "2026-12-05T09:00:00Z" },
    "binary_sensor.home_zone_1_triggered": { state: "off", last_changed: "2026-12-05T09:30:00Z" },
  };
  assert.equal(zoneLastChanged(zone, states).toISOString(), "2026-12-05T09:00:00.000Z");
  assert.equal(zoneLastChanged(zone, {}), null);
});

test("time options from Home Assistant's profile", () => {
  const hass = (locale) => ({ locale: { language: "it", ...locale }, config: { time_zone: "Europe/Rome" } });
  assert.deepEqual(timeOptions(hass({ time_zone: "server", time_format: "24" })), {
    language: "it",
    timeZone: "Europe/Rome",
    hour12: false,
  });
  assert.deepEqual(timeOptions(hass({ time_zone: "local", time_format: "12" })), {
    language: "it",
    timeZone: undefined,
    hour12: true,
  });
});

// ----------------------------------------------------------------- events

const EVENTS = [
  { timestamp: "2026-12-05T08:12:41+01:00", description_local: "Area disarmed", event: "area_disarmed", code: 12, ended: false, affected_areas: "Ground floor", authorized_by: "Master", device: "Hall keypad", via: "keypad_code", raw_hex_data: "6c001f0014" },
  { timestamp: "2026-12-05T08:12:38+01:00", description_local: "Valid code", event: "valid_code_at_keypad", code: 31, ended: false, authorized_by: "Master", device: "Hall keypad", via: "keypad_code" },
  { timestamp: "2026-12-05T07:58:02+01:00", description_local: "Zone alarm", event: "zone_alarm", code: 0, ended: true, zone: "Garage motion", affected_areas: "Garage" },
  { timestamp: "2026-12-04T22:41:10+01:00", description_local: "Area armed in away mode", event: "area_armed_in_away_mode", code: 9, ended: false, affected_areas: "Garage, Garden", scenario: "Night", device: "Remote", via: "remote", authorized_by: "Family" },
  { timestamp: "2026-12-04T19:05:44+01:00", description_local: "Exit time", event: "exit_time", code: 15, ended: false, affected_areas: "None" },
  { timestamp: "2026-12-01T19:05:44+01:00", description_local: "Mains failure", event: "mains_failure", code: 40, ended: true },
];

test("events by day, newest first, with where, who and how", () => {
  const days = eventDays(EVENTS, "all", demoPanel(), NOW, ROME, en);
  assert.deepEqual(days.map((day) => day.rows.length), [3, 2, 1]);
  assert.deepEqual(days.map((day) => day.label).slice(0, 2), ["Today", "Yesterday"]);
  assert.match(days[2].label, /^Tuesday,? 1 December$/);
  assert.deepEqual(days[0].rows[0], {
    index: 0,
    time: "08:12",
    event: "Area disarmed",
    where: "Hall keypad, Ground floor",
    who: "Master",
    how: "Code on a keypad",
    group: "arming",
    ended: false,
  });
  assert.equal(days[0].rows[2].where, "Garage motion, Garage");
  assert.equal(days[0].rows[2].ended, true);
  // A remote command: How tells it, and the table shows its short form
  assert.equal(days[1].rows[0].where, "Night, Garage, Garden");
  assert.equal(days[1].rows[0].how, "Remote");
  // An event only listed: no group, and no areas when it has none
  assert.equal(days[1].rows[1].group, null);
  assert.equal(days[1].rows[1].where, "");
});

test("events filtered by group, with their place in the log", () => {
  const panel = demoPanel();
  const alarms = eventDays(EVENTS, "alarms", panel, NOW, ROME, en);
  assert.deepEqual(alarms.flatMap((day) => day.rows.map((row) => row.index)), [2]);
  const arming = eventDays(EVENTS, "arming", panel, NOW, ROME, en);
  assert.deepEqual(arming.flatMap((day) => day.rows.map((row) => row.index)), [0, 3]);
  assert.deepEqual(eventDays(EVENTS, "tamper", panel, NOW, ROME, en), []);
  assert.deepEqual(eventDays([], "all", panel, NOW, ROME, en), []);
});

test("the page sizes: 10 by default, then 25, 50 or 100", () => {
  assert.deepEqual(PAGE_SIZES, [10, 25, 50, 100]);
  assert.equal(pageSize(undefined), 10);
  assert.equal(pageSize("25"), 25);
  assert.equal(pageSize(100), 100);
  assert.equal(pageSize(30), 10);
  assert.equal(pageSize("x"), 10);
});

test("pages of the events: newest first, kept within the pages", () => {
  assert.deepEqual(pageOf(48, 0, 10), { page: 0, pages: 5, start: 0, end: 10, total: 48 });
  assert.deepEqual(pageOf(48, 4, 10), { page: 4, pages: 5, start: 40, end: 48, total: 48 });
  // A page past the last (the log got shorter, or a smaller filter) is the last
  assert.deepEqual(pageOf(48, 9, 10), { page: 4, pages: 5, start: 40, end: 48, total: 48 });
  assert.deepEqual(pageOf(48, -1, 10).page, 0);
  assert.deepEqual(pageOf(48, 1, 25), { page: 1, pages: 2, start: 25, end: 48, total: 48 });
  assert.deepEqual(pageOf(10, 0, 10), { page: 0, pages: 1, start: 0, end: 10, total: 10 });
  assert.deepEqual(pageOf(0, 3, 10), { page: 0, pages: 1, start: 0, end: 0, total: 0 });
  assert.equal(pageRangeText(pageOf(48, 1, 10), en), "11–20 of 48");
  assert.equal(pageRangeText(pageOf(48, 4, 10), it), "41–48 di 48");
  assert.equal(pageRangeText(pageOf(0, 0, 10), en), "");
});

test("a page of events: filtered first, then paged, with day headings inside the page", () => {
  const panel = demoPanel();
  const all = filteredEvents(EVENTS, "all", panel);
  assert.deepEqual(all, [0, 1, 2, 3, 4, 5]);
  const first = eventDays(EVENTS, "all", panel, NOW, ROME, en, pageOf(all.length, 0, 2));
  assert.deepEqual(first.map((day) => [day.label, day.rows.map((row) => row.index)]), [["Today", [0, 1]]]);
  // The second page starts within today and goes on to yesterday: each day
  // has its heading on the page
  const second = eventDays(EVENTS, "all", panel, NOW, ROME, en, pageOf(all.length, 1, 2));
  assert.deepEqual(second.map((day) => [day.label, day.rows.map((row) => row.index)]), [
    ["Today", [2]],
    ["Yesterday", [3]],
  ]);
  // A filter applies before paging: the arming events are 0 and 3, and a
  // page asked past the end (as after changing the filter) is the last one
  const arming = filteredEvents(EVENTS, "arming", panel);
  assert.deepEqual(arming, [0, 3]);
  const range = pageOf(arming.length, 2, 10);
  assert.equal(range.page, 0);
  assert.deepEqual(
    eventDays(EVENTS, "arming", panel, NOW, ROME, en, range).flatMap((day) => day.rows.map((row) => row.index)),
    [0, 3]
  );
  // Without a page: every event of the filter
  assert.equal(eventDays(EVENTS, "all", panel, NOW, ROME, en).flatMap((day) => day.rows).length, 6);
});

test("Italian event days and how", () => {
  const options = { language: "it", timeZone: "Europe/Rome", hour12: false };
  const days = eventDays(EVENTS, "all", demoPanel(), NOW, options, it);
  assert.deepEqual(days.map((day) => day.label).slice(0, 2), ["Oggi", "Ieri"]);
  assert.match(days[2].label, /^martedì,? 1 dicembre$/);
  assert.equal(days[1].rows[0].how, "Da remoto");
  assert.equal(
    eventDetails(EVENTS[3], demoPanel(), options, it).rows.find((row) => row.label === "Come").value,
    "Da remoto: app, cloud, Home Assistant o software dell'installatore"
  );
  assert.equal(
    eventDetails(EVENTS[3], demoPanel(), options, it).rows.find((row) => row.label === "Dove"),
    undefined
  );
  // With the year (Intl puts a comma after the weekday on some versions)
  assert.match(dayLabel(new Date("2025-12-01T12:00:00Z"), NOW, ROME, en), /^Monday,? 1 December 2025$/);
});

test("the event pop-up: every detail, and the technical ones", () => {
  const details = eventDetails(EVENTS[0], demoPanel(), ROME, en);
  assert.equal(details.title, "Area disarmed");
  assert.match(details.when, /^Saturday,? 5 December 2026, 08:12:41$/);
  assert.deepEqual(details.rows, [
    { label: "Group", value: "Arming" },
    { label: "Areas", value: "Ground floor" },
    { label: "Who", value: "Master" },
    { label: "Where", value: "Hall keypad" },
    { label: "How", value: "Code on a keypad" },
    { label: "State", value: "Started" },
  ]);
  assert.deepEqual(details.technical, [
    { label: "Event type", value: "area_disarmed" },
    { label: "Event code", value: "12" },
    { label: "Raw data", value: "6c 00 1f 00 14" },
  ]);
  const ended = eventDetails(EVENTS[2], demoPanel(), ROME, it);
  assert.equal(ended.technical[0].value, "zone_alarm_ended");
  assert.deepEqual(ended.rows.at(-1), { label: "Stato", value: "Terminato" });
  assert.deepEqual(ended.rows[2], { label: "Zona", value: "Garage motion" });
});

test("the pop-up's technical details show that they open", () => {
  const html = technicalSection(eventDetails(EVENTS[0], demoPanel(), ROME, en).technical, en);
  const summary = html.match(/<summary>(.*)<\/summary>/)[1];
  assert.equal(
    summary,
    '<span>Technical details</span><span class="chev"><ha-icon icon="mdi:chevron-down"></ha-icon></span>',
  );
  assert.match(html, /^<details><summary>/);
  assert.match(html, /<span>Raw data<\/span><code>6c 00 1f 00 14<\/code>/);
  assert.match(technicalSection([], it), /<span>Dettagli tecnici<\/span>/);
  // No browser marker; the chevron turns when the details are open
  assert.match(DIALOG_STYLE, /summary \{[^}]*list-style: none;/);
  assert.match(DIALOG_STYLE, /summary::-webkit-details-marker \{ display: none; \}/);
  assert.match(DIALOG_STYLE, /details\[open\] summary \.chev \{ transform: rotate\(180deg\); \}/);
  assert.match(DIALOG_STYLE, /prefers-reduced-motion: reduce\) \{\s*summary \.chev \{ transition: none; \}/);
});

// ----------------------------------------------------------------- config

test("card configurations: what each card needs", () => {
  assert.doesNotThrow(() => checkConfig("panel", { type: "custom:inim-smartliving-alarm-card" }));
  assert.doesNotThrow(() => checkConfig("panel", { entry_id: "entry1" }));
  assert.throws(() => checkConfig("panel", { entry_id: "a", device_id: "b" }), /not both/);
  assert.throws(() => checkConfig("panel", { entry_id: 3 }), /entry_id/);
  assert.doesNotThrow(() => checkConfig("area", { area: 3 }));
  assert.throws(() => checkConfig("area", {}), /area must be/);
  assert.throws(() => checkConfig("area", { area: 0 }), /area must be/);
  assert.doesNotThrow(() => checkConfig("zones", { area: 2, title: "Upstairs" }));
  assert.doesNotThrow(() => checkConfig("zones", { zones: [1, 2, 54] }));
  assert.throws(() => checkConfig("zones", {}), /area or zones/);
  assert.throws(() => checkConfig("zones", { area: 1, zones: [1] }), /area or zones/);
  assert.throws(() => checkConfig("zones", { zones: [] }), /zones must be/);
  assert.throws(() => checkConfig("zones", { zones: ["x"] }), /zones must be/);
  assert.throws(() => checkConfig("zones", { area: 1, title: 3 }), /title/);
  assert.doesNotThrow(() => checkConfig("events", { entity: "sensor.home_event_log" }));
  assert.throws(() => checkConfig("events", { entity: 1 }), /entity/);
  for (const size of [10, 25, 50, 100, "25"]) {
    assert.doesNotThrow(() => checkConfig("events", { page_size: size }), String(size));
  }
  assert.throws(() => checkConfig("events", { page_size: 20 }), /page_size must be one of 10, 25, 50, 100/);
  assert.throws(() => checkConfig("events", { page_size: "all" }), /page_size/);
  assert.throws(() => checkConfig("events", null), /Invalid/);
});

test("which panel a card shows", () => {
  const home = demoPanel();
  const office = { ...demoPanel(), entry_id: "entry2", device_id: "device2" };
  assert.equal(choosePanel({ panels: [home] }, {}), home);
  assert.deepEqual(choosePanel({ panels: [home, office] }, {}), { error: "choosePanel" });
  assert.equal(choosePanel({ panels: [home, office] }, { entry_id: "entry2" }), office);
  assert.equal(choosePanel({ panels: [home, office] }, { device_id: "device1" }), home);
  assert.deepEqual(choosePanel({ panels: [home] }, { entry_id: "gone" }), { error: "panelNotFound" });
  assert.deepEqual(choosePanel({ panels: [] }, {}), { error: "noPanels" });
});

test("both languages have every text", () => {
  const keys = (value, prefix = "") =>
    Object.entries(value).flatMap(([key, item]) =>
      typeof item === "object" ? keys(item, `${prefix}${key}.`) : [`${prefix}${key}`]
    );
  assert.deepEqual(keys(it).sort(), keys(en).sort());
  assert.equal(texts("it-IT"), it);
  assert.equal(texts("de"), en);
});
