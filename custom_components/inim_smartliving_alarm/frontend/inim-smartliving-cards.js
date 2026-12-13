// Inim SmartLiving alarm cards: custom cards for Home Assistant dashboards.
//
// Four cards, for what the built-in cards can't do on this panel:
//
//   type: custom:inim-smartliving-alarm-card   the panel: state, scenarios,
//                                              zones not ready, faults,
//                                              bypassed zones, sirens and
//                                              calls, Custom scenario
//   type: custom:inim-smartliving-area-card    one area: state, marks, modes
//     area: 3
//   type: custom:inim-smartliving-zones-card   zones with an Included tick
//     area: 3          (or zones: [1, 2, 54]; title: optional)
//   type: custom:inim-smartliving-events-card  the panel's event log
//
// Each takes entry_id or device_id, needed only with several panels. The
// layout comes from the integration's inim_smartliving_alarm/dashboard
// command (one call per page, shared by the cards), the states from
// Home Assistant. Every arming or disarming asks first: the confirmation
// asks the panel which zones are not ready (readiness/check), and with
// zones not ready offers Arm anyway or Arm with bypass. The marks on the
// cards are a prediction pushed by readiness/subscribe, with no panel
// reads. Plain JavaScript without a build step or imports; loaded by the
// integration itself. The model functions are exported for the tests.

export const DOMAIN = "inim_smartliving_alarm";
export const CARDS = {
  panel: "inim-smartliving-alarm-card",
  area: "inim-smartliving-area-card",
  zones: "inim-smartliving-zones-card",
  events: "inim-smartliving-events-card",
};
const WS_DASHBOARD = `${DOMAIN}/dashboard`;
const WS_SUBSCRIBE = `${DOMAIN}/readiness/subscribe`;
const WS_PREDICT = `${DOMAIN}/readiness/predict`;
const WS_CHECK = `${DOMAIN}/readiness/check`;
const WS_COMMAND = `${DOMAIN}/command`;
const DIALOG_TAG = "inim-smartliving-dialog";
const EDITOR_TAG = "inim-smartliving-card-editor";
// The Alarm cards page of the documentation version the manifest links to
const DOCUMENTATION =
  "https://matteoraf.github.io/ha-inim_smartliving_alarm_panel/dev/alarm-cards/";
// How long the dashboard command's reply is shared by the cards of a page
const LAYOUT_REUSE_MS = 30000;

// The modes of an area, by the actions' words, in the order of the buttons
export const MODES = ["disarm", "total", "partial", "instant"];
const ARMING = new Set(["total", "partial", "instant"]);
// The area select's options
const SELECT_MODES = {
  disarmed: "disarm",
  armed_total: "total",
  armed_partial: "partial",
  armed_instant: "instant",
};
export const EVENT_GROUPS = ["alarms", "tamper", "faults", "arming", "bypass", "access"];

export const TEXTS = {
  en: {
    panelCard: "Inim SmartLiving panel",
    panelCardDescription:
      "The alarm panel's state, scenarios, zones not ready, faults, bypassed zones, sirens and calls, and a custom scenario.",
    areaCard: "Inim SmartLiving area",
    areaCardDescription: "One area's state, alarms and arming modes.",
    zonesCard: "Inim SmartLiving zones",
    zonesCardDescription: "Zones with their state and an Included tick.",
    eventsCard: "Inim SmartLiving events",
    eventsCardDescription: "The panel's events by day, with filters and every detail.",
    area: "Area",
    zone: "Zone",
    scenario: "Scenario",
    modes: { disarm: "Disarmed", total: "Away", partial: "Partial", instant: "Instant", keep: "No change" },
    modeWords: { disarm: "disarmed", total: "away", partial: "partial", instant: "instant", armed: "armed" },
    armed: "Armed · {mode}",
    armedOnly: "Armed",
    disarmed: "Disarmed",
    unavailable: "Unavailable",
    everyArea: "Every area {mode}",
    unchanged: "{areas} unchanged",
    noScenario: "No scenario active",
    activeScenario: "Active scenario: {name}",
    everyAreaDisarmed: "every area disarmed",
    active: "Active",
    notReady: "Not ready",
    notReadyTip: "Not ready: {zones}",
    zonesNotReadyAway: "{count} zones not ready to arm away",
    zoneNotReadyAway: "1 zone not ready to arm away",
    everyZoneReady: "Every zone is ready",
    noFaults: "No faults",
    faults: "Faults",
    bypassedZones: "Bypassed zones",
    noBypassed: "No zone is bypassed.",
    include: "Include",
    reincludeOnDisarm: "included again on disarm",
    reincludeRefused: "the panel refused to include it again",
    stopSirens: "Stop sirens and reset alarms",
    clearCalls: "Clear call queue",
    customScenario: "Custom scenario",
    customLead: "Choose a mode for each area, then send them together in one command.",
    now: "now {state}",
    noArea: "No area chosen yet.",
    sendTo: "Send to {count} areas…",
    sendToOne: "Send to 1 area…",
    zonesNotReady: "Zones not ready",
    predicted: "A prediction from the last states read; the confirmation asks the panel.",
    included: "Included",
    cantBypass: "can't be bypassed",
    notInCode: "not in your user code's areas",
    delayed: "delayed",
    bypassed: "bypassed",
    notReadyToArm: "Not ready to arm: {zones}",
    open: "Open",
    closed: "Closed",
    tamper: "Tamper",
    short: "Short circuit",
    alarm: "Alarm",
    alarmMemory: "Alarm memory",
    zoneState: "Zone {number} · {state}",
    changedToday: "Changed {time}",
    changedYesterday: "Changed yesterday {time}",
    changedOn: "Changed {date} {time}",
    zones: "Zones",
    otherZones: "Other zones",
    zoneCount: "{count} zones",
    oneZone: "1 zone",
    openCount: "{count} open",
    // The confirmation
    cancel: "Cancel",
    disarm: "Disarm",
    arm: "Arm",
    activate: "Activate",
    send: "Send",
    armAnyway: "Arm anyway",
    armWithBypass: "Arm with bypass",
    checking: "Asking the panel…",
    checkFailed: "The panel did not answer the check: {error}. The command checks again when sent.",
    disarmTitle: "Disarm {area}?",
    disarmLead: "{area} is {state} now.",
    disarmEvery: "Disarm every area?",
    armTitle: "Arm {area} in {mode} mode?",
    activateTitle: "Activate {name}?",
    sendTitle: "Send to {count} areas?",
    runsScenario: "Runs the scenario: {what}",
    allReady: "Every zone is ready.",
    fates: {
      bypass: "Arm with bypass bypasses it",
      delayed: "Delayed zone: not bypassed; close it before the exit time ends",
      blocksInstant: "Delayed zone: blocks instant arming",
      unbypassable: "Can't be bypassed",
      notInCode: "Not in your user code's areas",
    },
    noteBypass:
      "Arm with bypass bypasses {zones}, then arms. Home Assistant includes {them} again when {their} area is disarmed, wherever it's disarmed.",
    noteOnlyDelayed: "Only delayed zones are not ready: there is nothing to bypass.",
    noteCantBypass: "Arm with bypass is not available: {zones} can't be bypassed. Close it, or arm anyway.",
    noteBlocksInstant: "{zones} blocks instant arming: close it, or arm anyway.",
    it: "it",
    them: "them",
    its: "its",
    their: "their",
    and: "and",
    confirmStopSirens: "Stop the sirens and reset the alarms?",
    confirmClearCalls: "Clear the calls the panel still has to make?",
    stop: "Stop sirens",
    clear: "Clear",
    sent: "Sent",
    bypassTitle: "Bypass {zone}?",
    bypassLead: "One of its areas is armed.",
    bypass: "Bypass",
    code: "Code",
    enterCode: "Enter the code",
    deleteDigit: "Delete",
    clearCode: "Clear",
    wrongCode: "Wrong code",
    tooManyWrongCodes: "Too many wrong codes, try again in {seconds} s",
    // The events
    events: "Panel events",
    eventsHint: "Newest first · select a row for every detail",
    all: "All",
    groups: { alarms: "Alarms", tamper: "Tamper", faults: "Faults", arming: "Arming", bypass: "Bypass", access: "Access" },
    noEvents: "No events yet.",
    noGroupEvents: "No events in this group among the last ones read.",
    time: "Time",
    event: "Event",
    where: "Where",
    who: "Who",
    how: "How",
    today: "Today",
    yesterday: "Yesterday",
    group: "Group",
    areas: "Areas",
    state: "State",
    started: "Started",
    ended: "Ended",
    number: "Number",
    technical: "Technical details",
    eventType: "Event type",
    eventCode: "Event code",
    rawData: "Raw data",
    newer: "Newer",
    older: "Older",
    close: "Close",
    perPage: "Per page",
    pageRange: "{first}–{last} of {total}",
    newerPage: "Newer events",
    olderPage: "Older events",
    pageSizePicker: "Events per page",
    via: {
      keypad_code: "Code on a keypad",
      reader_key: "Key on a reader",
      remote: "Remote: app, cloud, Home Assistant or installer software",
      command_zone: "Command zone",
      patrol_time: "Patrol time",
      timer: "Timer",
      keypad_shortcut: "Shortcut on a keypad",
      telephone: "Telephone",
      user_code: "Bypassed by a user code",
      automatic: "Bypassed by the panel",
    },
    // Errors and the editor
    noPanels: "No Inim SmartLiving panel is loaded.",
    choosePanel: "Several panels are loaded: choose one in the card's settings.",
    panelNotFound: "The panel this card shows is not set up any more.",
    areaNotFound: "Area {number} is not imported.",
    panelPicker: "Panel",
    areaPicker: "Area",
    titlePicker: "Title",
    onePanel: "This card shows your panel.",
    yamlOnly: "The other options are set in YAML.",
  },
  it: {
    panelCard: "Centrale Inim SmartLiving",
    panelCardDescription:
      "Stato della centrale, scenari, zone non pronte, guasti, zone escluse, sirene e chiamate, e uno scenario personalizzato.",
    areaCard: "Area Inim SmartLiving",
    areaCardDescription: "Stato, allarmi e modalità di inserimento di un'area.",
    zonesCard: "Zone Inim SmartLiving",
    zonesCardDescription: "Le zone con il loro stato e la spunta Inclusa.",
    eventsCard: "Eventi Inim SmartLiving",
    eventsCardDescription: "Gli eventi della centrale per giorno, con filtri e ogni dettaglio.",
    area: "Area",
    zone: "Zona",
    scenario: "Scenario",
    modes: { disarm: "Disinserita", total: "Totale", partial: "Parziale", instant: "Immediata", keep: "Nessuna modifica" },
    modeWords: { disarm: "disinserita", total: "totale", partial: "parziale", instant: "immediata", armed: "inserita" },
    armed: "Inserita · {mode}",
    armedOnly: "Inserita",
    disarmed: "Disinserita",
    unavailable: "Non disponibile",
    everyArea: "Ogni area {mode}",
    unchanged: "{areas} senza modifiche",
    noScenario: "Nessuno scenario attivo",
    activeScenario: "Scenario attivo: {name}",
    everyAreaDisarmed: "ogni area disinserita",
    active: "Attivo",
    notReady: "Non pronto",
    notReadyTip: "Non pronto: {zones}",
    zonesNotReadyAway: "{count} zone non pronte per l'inserimento totale",
    zoneNotReadyAway: "1 zona non pronta per l'inserimento totale",
    everyZoneReady: "Ogni zona è pronta",
    noFaults: "Nessun guasto",
    faults: "Guasti",
    bypassedZones: "Zone escluse",
    noBypassed: "Nessuna zona è esclusa.",
    include: "Includi",
    reincludeOnDisarm: "reinclusa al disinserimento",
    reincludeRefused: "la centrale ha rifiutato di reincluderla",
    stopSirens: "Stop sirene e reset allarmi",
    clearCalls: "Cancella coda telefonica",
    customScenario: "Scenario personalizzato",
    customLead: "Scegli una modalità per ogni area, poi inviale insieme con un solo comando.",
    now: "ora {state}",
    noArea: "Nessuna area scelta.",
    sendTo: "Invia a {count} aree…",
    sendToOne: "Invia a 1 area…",
    zonesNotReady: "Zone non pronte",
    predicted: "Una previsione dagli ultimi stati letti; la conferma lo chiede alla centrale.",
    included: "Inclusa",
    cantBypass: "non può essere esclusa",
    notInCode: "non nelle aree del tuo codice utente",
    delayed: "ritardata",
    bypassed: "esclusa",
    notReadyToArm: "Non pronta per l'inserimento: {zones}",
    open: "Aperta",
    closed: "Chiusa",
    tamper: "Manomissione",
    short: "Cortocircuito",
    alarm: "Allarme",
    alarmMemory: "Memoria allarmi",
    zoneState: "Zona {number} · {state}",
    changedToday: "Cambiata alle {time}",
    changedYesterday: "Cambiata ieri alle {time}",
    changedOn: "Cambiata il {date} alle {time}",
    zones: "Zone",
    otherZones: "Altre zone",
    zoneCount: "{count} zone",
    oneZone: "1 zona",
    openCount: "{count} aperte",
    cancel: "Annulla",
    disarm: "Disinserisci",
    arm: "Inserisci",
    activate: "Attiva",
    send: "Invia",
    armAnyway: "Inserisci comunque",
    armWithBypass: "Inserisci con esclusione",
    checking: "Lo chiedo alla centrale…",
    checkFailed: "La centrale non ha risposto al controllo: {error}. Il comando controlla di nuovo quando viene inviato.",
    disarmTitle: "Disinserire {area}?",
    disarmLead: "{area} ora è {state}.",
    disarmEvery: "Disinserire ogni area?",
    armTitle: "Inserire {area} in modalità {mode}?",
    activateTitle: "Attivare {name}?",
    sendTitle: "Inviare a {count} aree?",
    runsScenario: "Esegue lo scenario: {what}",
    allReady: "Ogni zona è pronta.",
    fates: {
      bypass: "Inserisci con esclusione la esclude",
      delayed: "Zona ritardata: non esclusa; chiudila prima che finisca il tempo di uscita",
      blocksInstant: "Zona ritardata: blocca l'inserimento immediato",
      unbypassable: "Non può essere esclusa",
      notInCode: "Non nelle aree del tuo codice utente",
    },
    noteBypass:
      "Inserisci con esclusione esclude {zones}, poi inserisce. Home Assistant {them} reinclude quando {their} area viene disinserita, ovunque venga disinserita.",
    noteOnlyDelayed: "Solo zone ritardate non sono pronte: non c'è niente da escludere.",
    noteCantBypass: "Inserisci con esclusione non è disponibile: {zones} non può essere esclusa. Chiudila, o inserisci comunque.",
    noteBlocksInstant: "{zones} blocca l'inserimento immediato: chiudila, o inserisci comunque.",
    it: "la",
    them: "le",
    its: "la sua",
    their: "la loro",
    and: "e",
    confirmStopSirens: "Fermare le sirene e fare il reset degli allarmi?",
    confirmClearCalls: "Cancellare le chiamate che la centrale deve ancora fare?",
    stop: "Ferma sirene",
    clear: "Cancella",
    sent: "Inviato",
    bypassTitle: "Escludere {zone}?",
    bypassLead: "Una delle sue aree è inserita.",
    bypass: "Escludi",
    code: "Codice",
    enterCode: "Inserisci il codice",
    deleteDigit: "Elimina",
    clearCode: "Azzera",
    wrongCode: "Codice errato",
    tooManyWrongCodes: "Troppi codici errati, riprova tra {seconds} s",
    events: "Eventi della centrale",
    eventsHint: "Dal più recente · seleziona una riga per ogni dettaglio",
    all: "Tutti",
    groups: { alarms: "Allarmi", tamper: "Manomissioni", faults: "Guasti", arming: "Inserimenti", bypass: "Esclusioni", access: "Accessi" },
    noEvents: "Ancora nessun evento.",
    noGroupEvents: "Nessun evento di questo gruppo tra gli ultimi letti.",
    time: "Ora",
    event: "Evento",
    where: "Dove",
    who: "Chi",
    how: "Come",
    today: "Oggi",
    yesterday: "Ieri",
    group: "Gruppo",
    areas: "Aree",
    state: "Stato",
    started: "Iniziato",
    ended: "Terminato",
    number: "Numero",
    technical: "Dettagli tecnici",
    eventType: "Tipo di evento",
    eventCode: "Codice evento",
    rawData: "Dati grezzi",
    newer: "Più recente",
    older: "Meno recente",
    close: "Chiudi",
    perPage: "Per pagina",
    pageRange: "{first}–{last} di {total}",
    newerPage: "Eventi più recenti",
    olderPage: "Eventi meno recenti",
    pageSizePicker: "Eventi per pagina",
    via: {
      keypad_code: "Codice su una tastiera",
      reader_key: "Chiave su un lettore",
      remote: "Da remoto: app, cloud, Home Assistant o software dell'installatore",
      command_zone: "Zona di comando",
      patrol_time: "Tempo di ronda",
      timer: "Timer",
      keypad_shortcut: "Scorciatoia su una tastiera",
      telephone: "Telefono",
      user_code: "Esclusa da un codice utente",
      automatic: "Esclusa dalla centrale",
    },
    noPanels: "Nessuna centrale Inim SmartLiving è caricata.",
    choosePanel: "Sono caricate più centrali: scegline una nelle impostazioni della scheda.",
    panelNotFound: "La centrale mostrata da questa scheda non è più configurata.",
    areaNotFound: "L'area {number} non è importata.",
    panelPicker: "Centrale",
    areaPicker: "Area",
    titlePicker: "Titolo",
    onePanel: "Questa scheda mostra la tua centrale.",
    yamlOnly: "Le altre opzioni si impostano in YAML.",
  },
};

/** The texts in a language ("it", "it-IT"); English for any other. */
export function texts(language) {
  const code = String(language || "en").toLowerCase().split("-")[0];
  return TEXTS[code] || TEXTS.en;
}

/** A text with its {placeholders} filled in. */
export function fill(text, values = {}) {
  return String(text).replace(/\{(\w+)\}/g, (match, key) =>
    key in values ? String(values[key]) : match
  );
}

function hassLanguage(hass) {
  return hass?.locale?.language || hass?.language || "en";
}

/** A list of names: "a", "a and b", "a, b and c". */
export function joinNames(names, t) {
  if (names.length < 2) return names.join("");
  return `${names.slice(0, -1).join(", ")} ${t.and} ${names[names.length - 1]}`;
}

// ------------------------------------------------------------------ names

/** An area's name: its panel label, else "Area 3". */
export function areaName(panel, number, t) {
  const area = (panel?.areas || []).find((item) => item.number === Number(number));
  return area?.label || `${t.area} ${number}`;
}

/** A zone's facts from the dashboard command; null if not known. */
export function zoneFacts(panel, number) {
  return panel?.zones?.[String(number)] || null;
}

/** A zone's name: its panel label, else "Zone 3". */
export function zoneName(panel, number, t) {
  return zoneFacts(panel, number)?.label || `${t.zone} ${number}`;
}

/** Every zone the dashboard lists, with its entities, by number. */
export function listedZones(panel) {
  const zones = new Map();
  for (const group of panel?.zone_groups || []) {
    for (const zone of group.zones) zones.set(zone.number, zone);
  }
  return zones;
}

// ------------------------------------------------------------------ areas

/** An area's mode: disarm, total, partial or instant; "armed" when only
 * its switch tells (on); null when not known. */
export function areaMode(area, states) {
  const select = area?.select && states?.[area.select];
  if (select && select.state in SELECT_MODES) return SELECT_MODES[select.state];
  const toggle = area?.switch && states?.[area.switch];
  if (toggle?.state === "on") return "armed";
  if (toggle?.state === "off") return "disarm";
  return null;
}

/** "Disarmed", "Armed · Away"; "Unavailable" when not known. */
export function areaStateText(mode, t) {
  if (mode === null || mode === undefined) return t.unavailable;
  if (mode === "disarm") return t.disarmed;
  if (!(mode in t.modes)) return t.armedOnly;
  return fill(t.armed, { mode: t.modes[mode] });
}

/** A target's changes as text: "Ground floor partial · Garage away". */
function changesText(panel, modes, t) {
  return Object.entries(modes)
    .map(([area, mode]) => `${areaName(panel, area, t)} ${t.modeWords[mode]}`)
    .join(" · ");
}

// -------------------------------------------------------------- scenarios

/** What a scenario changes: area -> mode, without the areas it keeps. */
export function scenarioTarget(scenario) {
  const target = {};
  for (const [area, mode] of Object.entries(scenario?.actions || {})) {
    if (mode !== "keep" && mode !== "unknown") target[Number(area)] = mode;
  }
  return target;
}

/** What a scenario does, per area: "Every area away", or
 * "Ground floor partial · Garage away". */
export function scenarioSummary(panel, scenario, t) {
  const target = scenarioTarget(scenario);
  const areas = (panel?.areas || []).map((area) => area.number);
  const modes = new Set(Object.values(target));
  if (
    areas.length > 1 &&
    modes.size === 1 &&
    areas.every((area) => area in target)
  ) {
    return fill(t.everyArea, { mode: t.modeWords[[...modes][0]] });
  }
  return changesText(panel, target, t);
}

function scenarioName(scenario, t) {
  return scenario.label || `${t.scenario} ${scenario.number}`;
}

/** The active scenario's name: the scenario whose active sensor is on,
 * else the active scenario sensor's state; empty when none is known. */
export function activeScenarioName(panel, states, t) {
  const scenario = (panel?.scenarios || []).find(
    (item) => item.active && states?.[item.active]?.state === "on"
  );
  if (scenario) return scenarioName(scenario, t);
  const sensor = panel?.active_scenario ? states?.[panel.active_scenario] : undefined;
  return sensor && !["unknown", "unavailable", ""].includes(sensor.state) ? sensor.state : "";
}

/** Whether a target only disarms. */
function onlyDisarms(modes) {
  const values = Object.values(modes);
  return values.length > 0 && values.every((mode) => mode === "disarm");
}

// ----------------------------------------------------------- confirmation

/**
 * A command to confirm.
 *   { kind: "areas", modes: {3: "total"}, now: {3: "disarm"} }
 *   { kind: "scenario", scenario: {...} }
 *   { kind: "sirens", entity } / { kind: "calls", entity }
 *   { kind: "bypass", zone: 3, entity } (a restricted user, armed area)
 */

/** Whether one of a zone's areas is armed, or its mode is not known. */
export function zoneInArmedArea(panel, number, states) {
  const facts = zoneFacts(panel, number);
  return (facts?.areas || []).some((number) => {
    const area = (panel?.areas || []).find((item) => item.number === number);
    const mode = area ? areaMode(area, states) : null;
    return mode === null || mode !== "disarm";
  });
}

/** Whether the viewing user is restricted (the dashboard reply's code). */
export function isRestricted(panel) {
  return Boolean(panel?.code);
}

/** Whether a restricted viewer types the code for a request: disarming,
 * stopping the sirens, bypassing, a scenario that switches an output;
 * arming too when the options say so. Never for anyone else. */
export function needsCode(request, panel) {
  const code = panel?.code;
  if (!code) return false;
  if (request.kind === "sirens" || request.kind === "bypass") return true;
  if (request.kind === "calls") return false;
  let does;
  if (request.kind === "scenario") {
    does = new Set(request.scenario.guards || ["disarm", "arm", "output"]);
  } else {
    const modes = Object.values(requestModes(request));
    does = new Set();
    if (modes.includes("disarm")) does.add("disarm");
    if (modes.some((mode) => ARMING.has(mode))) does.add("arm");
  }
  return does.has("disarm") || does.has("output") || (does.has("arm") && Boolean(code.arm));
}

/** The readiness/check message for a request; null when nothing is
 * checked (disarming only, sirens and calls). */
export function checkMessage(request, entryId) {
  if (request.kind === "areas") {
    if (!Object.values(request.modes).some((mode) => ARMING.has(mode))) return null;
    return { type: WS_CHECK, entry_id: entryId, area_modes: stringKeys(request.modes) };
  }
  if (request.kind === "scenario") {
    if (!Object.values(scenarioTarget(request.scenario)).some((mode) => ARMING.has(mode))) {
      return null;
    }
    return { type: WS_CHECK, entry_id: entryId, scenario: request.scenario.number };
  }
  return null;
}

function stringKeys(modes) {
  return Object.fromEntries(Object.entries(modes).map(([key, value]) => [String(key), value]));
}

/** The modes a request sets, by area. */
function requestModes(request) {
  if (request.kind === "areas") return request.modes;
  if (request.kind === "scenario") return scenarioTarget(request.scenario);
  return {};
}

/** What becomes of a zone not ready with Arm with bypass. */
export function zoneFate(facts, instantAreas) {
  if (!facts) return "bypass"; // not known here: the action decides
  if (facts.delayed) {
    return facts.areas.some((area) => instantAreas.has(area)) ? "blocksInstant" : "delayed";
  }
  if (facts.unbypassable) return "unbypassable";
  if (!facts.operable) return "notInCode";
  return "bypass";
}

/**
 * The confirmation for a request: title, lead, zones not ready with their
 * fate, a note and the buttons. zones: the panel's answer (zone numbers),
 * undefined while it is asked, null when there is nothing to ask; error:
 * the check's error text. zoneState(number) gives a zone's state text.
 */
export function confirmation(request, panel, t, { zones, error, zoneState } = {}) {
  const modes = requestModes(request);
  const model = {
    title: "",
    lead: "",
    zonesTitle: t.zonesNotReady,
    zones: [],
    note: "",
    buttons: [],
    checking: false,
    error: "",
  };
  const cancel = { id: "cancel", label: t.cancel };
  // The code a restricted viewer types: its keypad
  model.code = needsCode(request, panel) ? panel.code.format : "";
  if (request.kind === "sirens" || request.kind === "calls") {
    const sirens = request.kind === "sirens";
    model.title = sirens ? t.confirmStopSirens : t.confirmClearCalls;
    model.buttons = [cancel, { id: "ok", label: sirens ? t.stop : t.clear, primary: true }];
    return model;
  }
  if (request.kind === "bypass") {
    model.title = fill(t.bypassTitle, { zone: zoneName(panel, request.zone, t) });
    model.lead = t.bypassLead;
    model.buttons = [cancel, { id: "ok", label: t.bypass, primary: true }];
    return model;
  }
  const disarming = onlyDisarms(modes);
  const areas = Object.keys(modes);
  if (request.kind === "scenario") {
    const name = scenarioName(request.scenario, t);
    model.title = disarming && areas.length === (panel?.areas || []).length && areas.length > 1
      ? t.disarmEvery
      : fill(t.activateTitle, { name });
    model.lead = fill(t.runsScenario, { what: scenarioSummary(panel, request.scenario, t) });
  } else if (areas.length === 1) {
    const [area] = areas;
    const name = areaName(panel, area, t);
    if (disarming) {
      model.title = fill(t.disarmTitle, { area: name });
      const now = request.now?.[area];
      model.lead = fill(t.disarmLead, { area: name, state: areaStateText(now, t).toLowerCase() });
    } else {
      model.title = fill(t.armTitle, { area: name, mode: t.modeWords[modes[area]] });
    }
  } else {
    model.title = fill(t.sendTitle, { count: areas.length });
    model.lead = changesText(panel, modes, t);
  }
  const okLabel = disarming
    ? t.disarm
    : request.kind === "scenario"
      ? t.activate
      : areas.length > 1
        ? t.send
        : t.arm;
  if (disarming || zones === null) {
    model.buttons = [cancel, { id: "ok", label: okLabel, primary: true }];
    return model;
  }
  if (zones === undefined) {
    model.checking = true;
    model.note = t.checking;
    model.buttons = [cancel, { id: "ok", label: okLabel, primary: true, disabled: true }];
    return model;
  }
  if (error) {
    model.error = fill(t.checkFailed, { error });
    model.buttons = [cancel, { id: "ok", label: okLabel, primary: true }];
    return model;
  }
  if (!zones.length) {
    if (!model.lead) model.lead = t.allReady;
    else model.lead = `${model.lead} · ${t.allReady}`;
    model.buttons = [cancel, { id: "ok", label: okLabel, primary: true }];
    return model;
  }
  const instant = new Set(
    Object.entries(modes)
      .filter(([, mode]) => mode === "instant")
      .map(([area]) => Number(area))
  );
  model.zones = zones.map((number) => {
    const facts = zoneFacts(panel, number);
    const fate = zoneFate(facts, instant);
    return {
      number,
      name: zoneName(panel, number, t),
      area: (facts?.areas || []).map((area) => areaName(panel, area, t)).join(", "),
      state: zoneState ? zoneState(number) : "",
      fate,
      text: t.fates[fate],
    };
  });
  const names = (fate) =>
    joinNames(model.zones.filter((zone) => zone.fate === fate).map((zone) => zone.name), t);
  const toBypass = model.zones.filter((zone) => zone.fate === "bypass");
  const blockers = model.zones.filter((zone) => ["unbypassable", "notInCode"].includes(zone.fate));
  let available = true;
  if (model.zones.some((zone) => zone.fate === "blocksInstant")) {
    model.note = fill(t.noteBlocksInstant, { zones: names("blocksInstant") });
    available = false;
  } else if (blockers.length) {
    model.note = fill(t.noteCantBypass, {
      zones: joinNames(blockers.map((zone) => zone.name), t),
    });
    available = false;
  } else if (!toBypass.length) {
    model.note = t.noteOnlyDelayed;
    available = false;
  } else {
    const many = toBypass.length > 1;
    model.note = fill(t.noteBypass, {
      zones: names("bypass"),
      them: many ? t.them : t.it,
      their: many ? t.their : t.its,
    });
  }
  model.buttons = [
    cancel,
    { id: "force", label: t.armAnyway },
    { id: "bypass", label: t.armWithBypass, primary: true, disabled: !available },
  ];
  return model;
}

/** The action a confirmed request calls: domain, service and data.
 * choice: "ok", "force" (Arm anyway) or "bypass" (Arm with bypass). */
export function serviceCall(request, choice, entryId) {
  if (request.kind === "sirens" || request.kind === "calls") {
    return { domain: "button", service: "press", data: { entity_id: request.entity } };
  }
  const extra = choice === "force" ? { force: true } : choice === "bypass" ? { bypass_not_ready: true } : {};
  if (request.kind === "scenario") {
    return {
      domain: DOMAIN,
      service: "activate_scenario",
      data: { config_entry_id: entryId, scenario: request.scenario.number, ...extra },
    };
  }
  return {
    domain: DOMAIN,
    service: "arm_area",
    data: { config_entry_id: entryId, area_modes: stringKeys(request.modes), ...extra },
  };
}

/** The command message a restricted viewer's confirmed request sends,
 * with the code typed (if any): the code never goes in an action call. */
export function commandMessage(request, choice, entryId, code) {
  const message = { type: WS_COMMAND, entry_id: entryId };
  if (code) message.code = code;
  if (choice === "force") message.force = true;
  if (choice === "bypass") message.bypass_not_ready = true;
  if (request.kind === "scenario") message.scenario = request.scenario.number;
  else if (request.kind === "areas") message.area_modes = stringKeys(request.modes);
  else if (request.kind === "sirens") message.stop_sirens = true;
  else if (request.kind === "bypass") message.bypass_zone = Number(request.zone);
  else return null;
  return message;
}

/** Whether a confirmed request goes through the command message: a
 * restricted viewer's, except the call queue (open to everyone). */
export function sendsCommand(request, panel) {
  return isRestricted(panel) && request.kind !== "calls";
}

/** An error's text: the code errors in the card's language. */
export function errorText(err, t) {
  const key = err?.translation_key;
  if (key === "wrong_code") return t.wrongCode;
  if (key === "code_required") return t.enterCode;
  if (key === "too_many_wrong_codes") {
    return fill(t.tooManyWrongCodes, { seconds: err.translation_placeholders?.seconds ?? "" });
  }
  return err?.message || String(err);
}

// ------------------------------------------------------------ readiness

/** The zones predicted not ready to arm each area away, without
 * repeats: [{ number, name, areas }]. */
export function notReadyAway(panel, readiness, t) {
  const found = new Map();
  for (const [area, zones] of Object.entries(readiness?.areas || {})) {
    for (const number of zones) {
      if (!found.has(number)) found.set(number, []);
      found.get(number).push(areaName(panel, area, t));
    }
  }
  return [...found.entries()]
    .sort(([a], [b]) => a - b)
    .map(([number, areas]) => ({ number, name: zoneName(panel, number, t), areas }));
}

/** A scenario's mark: active, or not ready with the zones named; none. */
export function scenarioMark(panel, scenario, readiness, states, t) {
  const active = scenario.active && states?.[scenario.active]?.state === "on";
  if (active) return { active: true, notReady: false, zones: "" };
  const zones = readiness?.scenarios?.[String(scenario.number)] || [];
  return {
    active: false,
    notReady: zones.length > 0,
    zones: zones.length
      ? fill(t.notReadyTip, { zones: joinNames(zones.map((zone) => zoneName(panel, zone, t)), t) })
      : "",
  };
}

/** The bypassed zones: those listed whose Included switch is off, and those
 * Home Assistant includes again on disarm. */
export function bypassedZones(panel, states, readiness, t) {
  const remembered = new Map((readiness?.reinclude || []).map((item) => [item.zone, item]));
  const result = [];
  const listed = listedZones(panel);
  const numbers = new Set(remembered.keys());
  for (const [number, zone] of listed) {
    if (zone.included && states?.[zone.included]?.state === "off") numbers.add(number);
  }
  for (const number of [...numbers].sort((a, b) => a - b)) {
    const zone = listed.get(number);
    const facts = zoneFacts(panel, number);
    const item = remembered.get(number);
    result.push({
      number,
      name: zoneName(panel, number, t),
      area: (facts?.areas || []).map((area) => areaName(panel, area, t)).join(", "),
      switch: zone?.included || null,
      reinclude: Boolean(item),
      refused: Boolean(item?.refused),
    });
  }
  return result;
}

// ------------------------------------------------------------------ zones

/** The zones a zones card shows: by number, else those of an area. */
export function zonesOfCard(panel, config) {
  const listed = listedZones(panel);
  if (Array.isArray(config.zones)) {
    return config.zones.map(Number).filter((number) => listed.has(number)).map((number) => listed.get(number));
  }
  const area = Number(config.area);
  return [...listed.values()].filter((zone) =>
    (zoneFacts(panel, zone.number)?.areas || []).includes(area)
  );
}

// The width from which the zones card shows its zones in two columns: two
// rows of about 290 px side by side
export const TWO_COLUMNS_FROM = 600;

/** How many rows the first of two columns of zones takes: the zones are
 * listed top to bottom, then on in the second column, so a group keeps its
 * order (5 zones: 3 in the first column, 2 in the second). */
export function zoneColumnRows(count) {
  return Math.max(1, Math.ceil(count / 2));
}

/** How a zone is now: tone ("", "warn", "bad"), state text and whether
 * it is open or bypassed. formatState(stateObj) gives Home Assistant's
 * text of a state. */
export function zoneStatus(zone, states, t, formatState) {
  const sensor = zone.sensor ? states?.[zone.sensor] : undefined;
  const status = sensor?.attributes?.status_text;
  const tamper = zone.tamper && states?.[zone.tamper]?.state === "on";
  const memory = zone.alarm_memory && states?.[zone.alarm_memory]?.state === "on";
  const included = zone.included ? states?.[zone.included]?.state : undefined;
  let text;
  if (status === "tamper" || (tamper && status !== "short")) text = t.tamper;
  else if (status === "short") text = t.short;
  else if (sensor?.attributes?.device_class && formatState) text = formatState(sensor);
  else if (sensor) text = status === "alarmed" || sensor.state === "on" ? t.open : t.closed;
  else text = "";
  const open = status === "alarmed";
  const bad = tamper || status === "tamper" || status === "short" || memory;
  const parts = [text];
  if (memory) parts.push(t.alarmMemory.toLowerCase());
  if (included === "off") parts.push(t.bypassed);
  return {
    tone: bad ? "bad" : open ? "warn" : "",
    text: parts.filter(Boolean).join(" · "),
    open,
    bypassed: included === "off",
  };
}

/** The latest last_changed of a zone's sensor and tamper entities. */
export function zoneLastChanged(zone, states) {
  const times = [zone.sensor, zone.tamper]
    .map((entity) => entity && states?.[entity]?.last_changed)
    .filter(Boolean)
    .map((value) => new Date(value))
    .filter((date) => !Number.isNaN(date.getTime()));
  if (!times.length) return null;
  return new Date(Math.max(...times.map((date) => date.getTime())));
}

// ------------------------------------------------------------------- time

/** The date and time options of Home Assistant's profile: the time zone
 * (its server's or the browser's) and 12 or 24 hours. */
export function timeOptions(hass) {
  const locale = hass?.locale || {};
  const timeZone =
    locale.time_zone === "local" ? undefined : hass?.config?.time_zone || undefined;
  const hour12 = locale.time_format === "12" ? true : locale.time_format === "24" ? false : undefined;
  return { language: hassLanguage(hass), timeZone, hour12 };
}

function parts(date, options, fields) {
  const format = new Intl.DateTimeFormat(options.language, {
    timeZone: options.timeZone,
    ...fields,
  });
  return Object.fromEntries(format.formatToParts(date).map((part) => [part.type, part.value]));
}

/** The day of a date in the time zone, as YYYY-MM-DD. */
export function dayKey(date, options) {
  const found = parts(date, { ...options, language: "en-US" }, {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  });
  return `${found.year}-${found.month}-${found.day}`;
}

function dayBefore(key) {
  const [year, month, day] = key.split("-").map(Number);
  const date = new Date(Date.UTC(year, month - 1, day - 1));
  return date.toISOString().slice(0, 10);
}

/** A time as hours and minutes ("18:02"), or with seconds. */
export function formatTime(date, options, seconds = false) {
  return new Intl.DateTimeFormat(options.language, {
    timeZone: options.timeZone,
    hour: "2-digit",
    minute: "2-digit",
    ...(seconds ? { second: "2-digit" } : {}),
    ...(options.hour12 === undefined ? {} : { hour12: options.hour12 }),
  }).format(date);
}

function formatDay(date, options, now, withWeekday) {
  const sameYear = dayKey(date, options).slice(0, 4) === dayKey(now, options).slice(0, 4);
  return new Intl.DateTimeFormat(options.language, {
    timeZone: options.timeZone,
    ...(withWeekday ? { weekday: "long" } : {}),
    day: "numeric",
    month: withWeekday ? "long" : "short",
    ...(sameYear ? {} : { year: "numeric" }),
  }).format(date);
}

/** "Changed 18:02" today, "Changed yesterday 18:02", "Changed 3 Dec 18:02". */
export function lastChangedText(date, now, options, t) {
  if (!date) return "";
  const time = formatTime(date, options);
  const day = dayKey(date, options);
  const today = dayKey(now, options);
  if (day === today) return fill(t.changedToday, { time });
  if (day === dayBefore(today)) return fill(t.changedYesterday, { time });
  return fill(t.changedOn, { date: formatDay(date, options, now, false), time });
}

/** A day's heading: "Today", "Yesterday", or "Thursday 3 December". */
export function dayLabel(date, now, options, t) {
  const day = dayKey(date, options);
  const today = dayKey(now, options);
  if (day === today) return t.today;
  if (day === dayBefore(today)) return t.yesterday;
  return formatDay(date, options, now, true);
}

// ----------------------------------------------------------------- events

/** An event's group (alarms, tamper, ...); null for one only listed. */
export function eventGroup(event, panel) {
  return panel?.event_groups?.[String(event.code)] || null;
}

// The ways an event's How tells where it came from: its place is not
// repeated under Where
const REMOTE_WAYS = new Set(["remote", "telephone"]);

/** The keypad, reader or other place an event came from; empty when its
 * How tells (a remote command, the telephone). */
function eventPlace(event) {
  return REMOTE_WAYS.has(event.via) ? "" : event.device;
}

/** Where an event happened: its zone, scenario, keypad, reader, ... and
 * the areas. */
export function eventWhere(event) {
  const areas = event.affected_areas && event.affected_areas !== "None" ? event.affected_areas : "";
  const found = [];
  for (const value of [
    event.zone,
    event.scenario,
    eventPlace(event),
    event.keypad,
    event.reader,
    event.expander,
    event.siren,
    event.timer,
    event.phone_number,
    event.programmable_event,
    event.emergency_key,
    areas,
  ]) {
    if (value && !found.includes(value)) found.push(value);
  }
  return found.join(", ");
}

/** How an event happened, in the language; empty when not told. */
export function eventHow(event, t) {
  return (event.via && t.via[event.via]) || "";
}

/** The places in the log of the events of a group ("all" for every one),
 * newest first. */
export function filteredEvents(events, filter, panel) {
  const found = [];
  (events || []).forEach((event, index) => {
    if (filter === "all" || eventGroup(event, panel) === filter) found.push(index);
  });
  return found;
}

/** The page sizes the events card offers, and its default. */
export const PAGE_SIZES = [10, 25, 50, 100];
export const DEFAULT_PAGE_SIZE = 10;

/** A page size: one of PAGE_SIZES, else the default. */
export function pageSize(value) {
  const size = Number(value);
  return PAGE_SIZES.includes(size) ? size : DEFAULT_PAGE_SIZE;
}

/** One page of a list: page (0 is the newest; kept within the pages), the
 * number of pages, and the first and last position shown (0-based, end
 * excluded). */
export function pageOf(total, page, size) {
  const pages = Math.max(1, Math.ceil(total / size));
  const current = Math.min(Math.max(0, Math.trunc(Number(page) || 0)), pages - 1);
  const start = Math.min(current * size, total);
  return { page: current, pages, start, end: Math.min(start + size, total), total };
}

/** "11–20 of 48"; empty when there is nothing to show. */
export function pageRangeText(range, t) {
  if (!range.total) return "";
  return fill(t.pageRange, { first: range.start + 1, last: range.end, total: range.total });
}

/** The events of a group ("all" for every one), with their index in the
 * log, by day, newest first; only those of a page when range is given
 * (see pageOf). */
export function eventDays(events, filter, panel, now, options, t, range) {
  const days = [];
  let indices = filteredEvents(events, filter, panel);
  if (range) indices = indices.slice(range.start, range.end);
  for (const index of indices) {
    const event = events[index];
    const group = eventGroup(event, panel);
    const date = new Date(event.timestamp);
    const key = dayKey(date, options);
    let day = days[days.length - 1];
    if (!day || day.key !== key) {
      day = { key, label: dayLabel(date, now, options, t), rows: [] };
      days.push(day);
    }
    day.rows.push({
      index,
      time: formatTime(date, options),
      event: event.description_local || event.description || event.event,
      where: eventWhere(event),
      who: event.authorized_by || "",
      // The short form: "Remote" for "Remote: app, cloud, Home Assistant or installer software"
      how: eventHow(event, t).split(":")[0],
      group,
      ended: Boolean(event.ended),
    });
  }
  return days;
}

/** An event's pop-up: title, time to the second, its details and the
 * technical ones. */
export function eventDetails(event, panel, options, t) {
  const date = new Date(event.timestamp);
  const group = eventGroup(event, panel);
  const when = `${new Intl.DateTimeFormat(options.language, {
    timeZone: options.timeZone,
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
  }).format(date)}, ${formatTime(date, options, true)}`;
  const areas = event.affected_areas && event.affected_areas !== "None" ? event.affected_areas : "";
  const rows = [
    [t.group, group ? t.groups[group] : ""],
    [t.areas, areas],
    [t.zone, event.zone],
    [t.scenario, event.scenario],
    [t.who, event.authorized_by],
    [t.where, [eventPlace(event), event.keypad, event.reader, event.expander, event.siren, event.timer, event.phone_number]
      .filter((value, index, all) => value && all.indexOf(value) === index)
      .join(", ")],
    [t.how, eventHow(event, t)],
    [t.number, event.number],
    [t.state, event.ended ? t.ended : t.started],
  ]
    .filter(([, value]) => value !== undefined && value !== null && value !== "")
    .map(([label, value]) => ({ label, value: String(value) }));
  return {
    title: event.description_local || event.description || event.event,
    when,
    group,
    ended: Boolean(event.ended),
    rows,
    technical: [
      { label: t.eventType, value: `${event.event}${event.ended ? "_ended" : ""}` },
      { label: t.eventCode, value: String(event.code) },
      { label: t.rawData, value: String(event.raw_hex_data || "").replace(/(..)(?!$)/g, "$1 ") },
    ],
  };
}

/** The pop-up's technical details: closed at first, opened from its title,
 * whose chevron shows that it opens. */
export function technicalSection(rows, t) {
  return `<details><summary><span>${escape(t.technical)}</span><span class="chev">${icon("mdi:chevron-down")}</span></summary><div class="grid">${rows
    .map((row) => `<span>${escape(row.label)}</span><code>${escape(row.value)}</code>`)
    .join("")}</div></details>`;
}

// ----------------------------------------------------------------- config

/** Check a card's configuration; throws with what is wrong. */
export function checkConfig(kind, config) {
  if (!config || typeof config !== "object") throw new Error("Invalid configuration");
  if (config.entry_id !== undefined && typeof config.entry_id !== "string") {
    throw new Error("entry_id must be text");
  }
  if (config.device_id !== undefined && typeof config.device_id !== "string") {
    throw new Error("device_id must be text");
  }
  if (config.entry_id && config.device_id) {
    throw new Error("Give entry_id or device_id, not both");
  }
  const positive = (value) => Number.isInteger(Number(value)) && Number(value) >= 1;
  if (kind === "area" && !positive(config.area)) {
    throw new Error("area must be an area number, e.g. area: 3");
  }
  if (kind === "zones") {
    const hasZones = config.zones !== undefined;
    const hasArea = config.area !== undefined;
    if (hasZones === hasArea) throw new Error("Give area or zones, one of the two");
    if (hasArea && !positive(config.area)) throw new Error("area must be an area number, e.g. area: 3");
    if (hasZones && !(Array.isArray(config.zones) && config.zones.length && config.zones.every(positive))) {
      throw new Error("zones must be a list of zone numbers, e.g. zones: [1, 2]");
    }
    if (config.title !== undefined && typeof config.title !== "string") throw new Error("title must be text");
  }
  if (kind === "events" && config.entity !== undefined && typeof config.entity !== "string") {
    throw new Error("entity must be an entity ID");
  }
  if (kind === "events" && config.page_size !== undefined && !PAGE_SIZES.includes(Number(config.page_size))) {
    throw new Error(`page_size must be one of ${PAGE_SIZES.join(", ")}`);
  }
  return config;
}

/** The panel a card shows, from the dashboard command's reply. */
export function choosePanel(reply, config) {
  const panels = reply?.panels || [];
  if (config.entry_id || config.device_id) {
    return panels.find(
      (panel) => panel.entry_id === config.entry_id || (config.device_id && panel.device_id === config.device_id)
    ) || { error: "panelNotFound" };
  }
  if (!panels.length) return { error: "noPanels" };
  if (panels.length > 1) return { error: "choosePanel" };
  return panels[0];
}

// -------------------------------------------------------------- the page

// Shared by the cards of a page: the dashboard command's reply, and one
// readiness subscription per panel
const layouts = new Map();
const readinessHubs = new Map();

function loadLayout(hass, config) {
  const key = config.entry_id ? `e:${config.entry_id}` : config.device_id ? `d:${config.device_id}` : "all";
  const kept = layouts.get(key);
  if (kept && Date.now() - kept.at < LAYOUT_REUSE_MS) return kept.promise;
  const message = { type: WS_DASHBOARD };
  if (config.entry_id) message.entry_id = config.entry_id;
  else if (config.device_id) message.device_id = config.device_id;
  const promise = hass.callWS(message).catch(() => ({ panels: [] }));
  layouts.set(key, { at: Date.now(), promise });
  return promise;
}

function subscribeReadiness(hass, entryId, listener) {
  let hub = readinessHubs.get(entryId);
  if (!hub) {
    hub = { listeners: new Set(), value: undefined, unsubscribe: undefined };
    readinessHubs.set(entryId, hub);
    hub.unsubscribe = hass.connection
      .subscribeMessage(
        (value) => {
          hub.value = value;
          for (const each of hub.listeners) each(value);
        },
        { type: WS_SUBSCRIBE, entry_id: entryId }
      )
      .catch(() => undefined);
  }
  hub.listeners.add(listener);
  if (hub.value !== undefined) listener(hub.value);
  return () => {
    hub.listeners.delete(listener);
    if (hub.listeners.size) return;
    readinessHubs.delete(entryId);
    hub.unsubscribe.then((undo) => undo && undo()).catch(() => undefined);
  };
}

// ------------------------------------------------------------- rendering

function escape(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

const STYLE = `
  :host { display: block; }
  ha-card { padding: 16px; display: flex; flex-direction: column; gap: 12px; }
  .row { display: flex; align-items: center; gap: 12px; min-width: 0; }
  .grow { flex: 1; min-width: 0; }
  .name { font-weight: 500; }
  .sub { font-size: 13px; color: var(--secondary-text-color); }
  .small { font-size: 12px; color: var(--secondary-text-color); }
  .title { font-size: 16px; font-weight: 500; }
  .warn { color: var(--warning-color); }
  .bad { color: var(--error-color); }
  .ic { width: 40px; height: 40px; border-radius: 50%; flex: none; display: flex;
    align-items: center; justify-content: center; color: var(--state-icon-color, var(--secondary-text-color));
    background: color-mix(in srgb, var(--secondary-text-color) 12%, transparent); }
  .ic.on { color: var(--primary-color); background: color-mix(in srgb, var(--primary-color) 15%, transparent); }
  .ic.warn { color: var(--warning-color); background: color-mix(in srgb, var(--warning-color) 15%, transparent); }
  .ic.bad { color: var(--error-color); background: color-mix(in srgb, var(--error-color) 15%, transparent); }
  .ic.lg { width: 56px; height: 56px; --mdc-icon-size: 30px; }
  .ic.tiny { width: 28px; height: 28px; --mdc-icon-size: 16px; }
  .mark { border-radius: 10px; padding: 3px 8px; font-size: 11px; font-weight: 500; white-space: nowrap; }
  .mark.alarm { background: var(--error-color); color: var(--text-primary-color, #fff); }
  .mark.bad { background: color-mix(in srgb, var(--error-color) 15%, transparent); color: var(--error-color); }
  .mark.warn { background: color-mix(in srgb, var(--warning-color) 15%, transparent); color: var(--warning-color); }
  .mark.on { background: var(--primary-color); color: var(--text-primary-color, #fff); }
  .marks { display: flex; flex-wrap: wrap; gap: 4px; justify-content: flex-end; }
  button { font: inherit; color: inherit; }
  .mb { border: 1px solid var(--divider-color); background: var(--card-background-color);
    color: var(--primary-text-color); border-radius: 8px; padding: 0 10px; min-height: 32px;
    font-size: 13px; font-weight: 500; cursor: pointer; }
  .mb.sel { border-color: var(--primary-color); color: var(--primary-color);
    background: color-mix(in srgb, var(--primary-color) 12%, transparent); }
  .mb:disabled { opacity: .5; cursor: default; }
  .mb:focus-visible, .big:focus-visible, .side:focus-visible, .ev:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 1px; }
  .modes { display: flex; flex-wrap: wrap; gap: 6px; }
  .box { border-radius: 10px; padding: 10px 12px; font-size: 13px; }
  .box.warn { background: color-mix(in srgb, var(--warning-color) 14%, transparent); color: var(--warning-color); }
  .box.ok { background: color-mix(in srgb, var(--success-color) 14%, transparent); color: var(--success-color); font-weight: 500; }
  .box.bad { background: color-mix(in srgb, var(--error-color) 14%, transparent); color: var(--error-color); }
  .box .title { font-size: 13px; }
  .tick { display: flex; align-items: center; gap: 6px; font-size: 12px; color: var(--secondary-text-color); white-space: nowrap; }
  .tick input { width: 18px; height: 18px; margin: 0; accent-color: var(--primary-color); }
  .empty { color: var(--secondary-text-color); font-size: 14px; }
  .error { color: var(--error-color); font-size: 14px; }
`;

const PANEL_STYLE = `
  .top { display: flex; flex-wrap: wrap; gap: 20px; align-items: flex-start; }
  .main { flex: 1 1 420px; min-width: 0; display: flex; flex-direction: column; gap: 14px; }
  .aside { flex: 1 1 260px; min-width: 0; display: flex; flex-direction: column; gap: 10px; }
  .state { font-size: 22px; font-weight: 500; }
  .scenarios { display: grid; grid-template-columns: repeat(auto-fill, minmax(160px, 1fr)); gap: 8px; }
  .big { border: 1px solid var(--divider-color); background: var(--card-background-color);
    color: var(--primary-text-color); border-radius: 12px; min-height: 64px; padding: 10px 12px;
    display: flex; flex-direction: column; align-items: flex-start; justify-content: center; gap: 2px;
    cursor: pointer; text-align: left; }
  .big.sel { border-color: var(--primary-color); color: var(--primary-color);
    background: color-mix(in srgb, var(--primary-color) 12%, transparent); }
  .big .head { display: flex; gap: 6px; align-items: center; width: 100%; }
  .big .label { font-size: 16px; font-weight: 500; flex: 1; }
  .big .what { font-size: 12px; opacity: .8; }
  .big .why { font-size: 12px; color: var(--warning-color); }
  .list { border: 1px solid var(--divider-color); border-radius: 10px; padding: 8px 12px;
    display: flex; flex-direction: column; gap: 2px; }
  .list .row { min-height: 40px; font-size: 14px; }
  .side { display: flex; align-items: center; gap: 10px; border: 1px solid var(--divider-color);
    background: var(--card-background-color); color: var(--primary-text-color); border-radius: 12px;
    min-height: 48px; padding: 0 12px; font-size: 14px; font-weight: 500; cursor: pointer; width: 100%; text-align: left; }
  .fold { align-self: flex-start; min-height: 40px; min-width: 240px; font-size: 14px; padding: 0 14px;
    display: flex; align-items: center; justify-content: space-between; gap: 6px; }
  .custom { border-top: 1px solid var(--divider-color); padding-top: 12px; display: flex; flex-direction: column; gap: 12px; }
  .plan { display: grid; grid-template-columns: repeat(auto-fill, minmax(340px, 1fr)); gap: 10px 20px; }
  .plan .head { display: flex; justify-content: space-between; gap: 8px; font-size: 14px; }
  .bottom { display: flex; flex-wrap: wrap; gap: 20px; align-items: flex-end; }
  .bottom .zones { flex: 1 1 360px; min-width: 0; display: flex; flex-direction: column; gap: 8px; }
  .bottom .go { flex: 1 1 220px; display: flex; flex-direction: column; gap: 8px; align-items: flex-end; text-align: right; }
  .primary { border: 0; border-radius: 10px; padding: 0 16px; min-height: 40px; font-size: 14px; font-weight: 500;
    cursor: pointer; background: var(--primary-color); color: var(--text-primary-color, #fff); }
  .primary:disabled { opacity: .45; cursor: default; }
`;

// One column; two from the card's own width on (not the window's): top to
// bottom, then the second column
const ZONES_STYLE = `
  .zwrap { container: zones / inline-size; }
  .zones { display: grid; grid-template-columns: minmax(0, 1fr); gap: 12px 24px; }
  @container zones (min-width: ${TWO_COLUMNS_FROM}px) {
    .zones { grid-template-columns: repeat(2, minmax(0, 1fr)); grid-template-rows: repeat(var(--rows), auto);
      grid-auto-flow: column; }
  }
`;

const EVENTS_STYLE = `
  .chips { display: flex; flex-wrap: wrap; gap: 6px; }
  .chips .mb { border-radius: 16px; padding: 0 12px; }
  .table { container-type: inline-size; }
  .ev, .evhead { display: grid; grid-template-columns: 72px minmax(150px, 1.5fr) minmax(130px, 1.5fr) minmax(90px, 1fr) minmax(110px, 1fr) 20px;
    column-gap: 12px; align-items: center; }
  .evhead { padding: 4px 8px; font-size: 12px; font-weight: 500; color: var(--secondary-text-color); }
  .ev { all: unset; box-sizing: border-box; display: grid; width: 100%; padding: 8px; cursor: pointer;
    border-bottom: 1px solid var(--divider-color); font-size: 14px;
    grid-template-columns: 72px minmax(150px, 1.5fr) minmax(130px, 1.5fr) minmax(90px, 1fr) minmax(110px, 1fr) 20px; column-gap: 12px; align-items: center; }
  .ev:hover { background: color-mix(in srgb, var(--primary-text-color) 6%, transparent); }
  .ev.ended { color: var(--secondary-text-color); }
  .ev .what { display: flex; align-items: center; gap: 8px; }
  .ev .how { color: var(--secondary-text-color); }
  .time { font-variant-numeric: tabular-nums; }
  .pager { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .pager label { display: flex; align-items: center; gap: 6px; }
  .pager select { font: inherit; font-size: 13px; color: var(--primary-text-color); background: var(--card-background-color);
    border: 1px solid var(--divider-color); border-radius: 8px; min-height: 32px; padding: 0 6px; }
  .pager .nav { width: 36px; padding: 0; display: flex; align-items: center; justify-content: center; }
  .day { padding: 12px 8px 4px; font-size: 12px; font-weight: 700; color: var(--secondary-text-color);
    border-bottom: 1px solid var(--divider-color); }
  @container (max-width: 600px) {
    .evhead { display: none; }
    .ev { grid-template-columns: 64px 1fr 20px; row-gap: 2px; }
    .ev .what { grid-column: 2; }
    .ev .where, .ev .who, .ev .how { grid-column: 2; font-size: 12px; color: var(--secondary-text-color); }
    .ev .who:empty, .ev .how:empty { display: none; }
    .ev .chev { grid-column: 3; grid-row: 1; }
  }
`;

export const DIALOG_STYLE = `
  :host { position: fixed; inset: 0; z-index: 9; display: flex; align-items: center; justify-content: center;
    padding: 16px; background: rgba(0, 0, 0, .45); font-family: var(--paper-font-body1_-_font-family, Roboto, sans-serif);
    color: var(--primary-text-color); }
  .dlg { width: 100%; max-width: 520px; max-height: calc(100vh - 32px); overflow: auto; border-radius: 16px;
    background: var(--card-background-color, var(--ha-card-background, #fff)); box-shadow: 0 12px 40px rgba(0, 0, 0, .3); }
  .head { display: flex; align-items: flex-start; gap: 12px; padding: 18px 18px 6px; }
  h2 { margin: 0; font-size: 18px; font-weight: 500; }
  .sub { font-size: 13px; color: var(--secondary-text-color); margin-top: 4px; }
  .body { padding: 6px 18px; display: flex; flex-direction: column; gap: 8px; font-size: 14px; }
  .zt { font-size: 13px; font-weight: 500; color: var(--warning-color); }
  .zone { display: flex; gap: 10px; align-items: flex-start; }
  .zone .sub { margin: 0; }
  .zone .fate { font-size: 12px; color: var(--secondary-text-color); }
  .zone .fate.bad { color: var(--error-color); }
  .note { font-size: 13px; border-radius: 8px; padding: 8px 10px;
    background: color-mix(in srgb, var(--primary-text-color) 7%, transparent); }
  .error { font-size: 13px; color: var(--error-color); }
  .ic { width: 28px; height: 28px; border-radius: 50%; flex: none; display: flex; align-items: center; justify-content: center;
    --mdc-icon-size: 16px; color: var(--warning-color); background: color-mix(in srgb, var(--warning-color) 15%, transparent); }
  .ic.bad { color: var(--error-color); background: color-mix(in srgb, var(--error-color) 15%, transparent); }
  .ic.on { color: var(--primary-color); background: color-mix(in srgb, var(--primary-color) 15%, transparent); }
  .ic.big { width: 40px; height: 40px; --mdc-icon-size: 20px; }
  .ic.plain { color: var(--secondary-text-color); background: color-mix(in srgb, var(--secondary-text-color) 12%, transparent); }
  dl { margin: 0; padding: 4px 18px 12px; display: grid; grid-template-columns: 130px 1fr; row-gap: 10px; column-gap: 12px; font-size: 14px; }
  dt { color: var(--secondary-text-color); }
  dd { margin: 0; }
  details { margin: 0 18px 12px; font-size: 13px; color: var(--secondary-text-color); }
  summary { cursor: pointer; min-height: 32px; display: flex; align-items: center; justify-content: space-between; gap: 8px;
    list-style: none; border-radius: 4px; color: var(--primary-text-color); }
  summary::-webkit-details-marker { display: none; }
  summary:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
  summary .chev { display: flex; --mdc-icon-size: 20px; color: var(--secondary-text-color); transition: transform .2s ease; }
  details[open] summary .chev { transform: rotate(180deg); }
  @media (prefers-reduced-motion: reduce) {
    summary .chev { transition: none; }
  }
  details .grid { display: grid; grid-template-columns: 130px 1fr; row-gap: 6px; column-gap: 12px; padding-top: 6px; }
  code { word-break: break-all; }
  .foot { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 8px; padding: 14px 18px 18px; margin-top: 6px;
    border-top: 1px solid var(--divider-color); }
  .foot.split { justify-content: space-between; }
  .foot .left { display: flex; gap: 8px; }
  button { font: inherit; border-radius: 10px; padding: 0 16px; min-height: 40px; font-size: 14px; font-weight: 500;
    cursor: pointer; border: 1px solid var(--divider-color); background: transparent; color: var(--primary-color); }
  button.primary { border: 0; background: var(--primary-color); color: var(--text-primary-color, #fff); }
  button:disabled { opacity: .45; cursor: default; }
  button:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
  button.x { border: 0; min-height: 40px; width: 40px; padding: 0; color: var(--secondary-text-color); }
  .codef { display: flex; flex-direction: column; gap: 6px; font-size: 13px; color: var(--secondary-text-color); }
  input.code { font: inherit; font-size: 20px; letter-spacing: 4px; text-align: center; min-height: 44px; border-radius: 10px;
    border: 1px solid var(--divider-color); padding: 0 12px; color: var(--primary-text-color); background: transparent; }
  input.code:focus { outline: 2px solid var(--primary-color); outline-offset: 1px; }
  .keypad { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
  .keypad button { min-height: 48px; font-size: 18px; color: var(--primary-text-color); }
  .keypad button.small { font-size: 13px; color: var(--primary-color); }
  @media (max-width: 600px) {
    :host { padding: 0; align-items: stretch; }
    .dlg { max-width: none; max-height: none; border-radius: 0; display: flex; flex-direction: column; box-sizing: border-box;
      padding: env(safe-area-inset-top) env(safe-area-inset-right) env(safe-area-inset-bottom) env(safe-area-inset-left); }
    .foot { margin-top: auto; }
    dl, details .grid { grid-template-columns: 110px 1fr; }
  }
`;

const ZONE_ICONS = {
  door: ["mdi:door-closed", "mdi:door-open"],
  garage_door: ["mdi:garage", "mdi:garage-open"],
  window: ["mdi:window-closed", "mdi:window-open"],
  opening: ["mdi:square-outline", "mdi:square-rounded-badge-outline"],
  motion: ["mdi:motion-sensor-off", "mdi:motion-sensor"],
  occupancy: ["mdi:home-outline", "mdi:home"],
  presence: ["mdi:home-outline", "mdi:home"],
  vibration: ["mdi:crop-portrait", "mdi:vibrate"],
  smoke: ["mdi:smoke-detector-variant", "mdi:smoke-detector-variant-alert"],
  gas: ["mdi:shield-check", "mdi:alert"],
  moisture: ["mdi:water-off", "mdi:water"],
  safety: ["mdi:shield-check", "mdi:alert"],
  tamper: ["mdi:check-circle", "mdi:alert-circle"],
};

function zoneIcon(stateObj) {
  if (stateObj?.attributes?.icon) return stateObj.attributes.icon;
  const icons = ZONE_ICONS[stateObj?.attributes?.device_class] || ["mdi:shield-outline", "mdi:shield-alert-outline"];
  return stateObj?.state === "on" ? icons[1] : icons[0];
}

const GROUP_ICONS = {
  alarms: "mdi:alarm-light-outline",
  tamper: "mdi:shield-alert-outline",
  faults: "mdi:alert-outline",
  arming: "mdi:shield-lock-outline",
  bypass: "mdi:debug-step-over",
  access: "mdi:key-outline",
};
const GROUP_TONES = { alarms: "bad", tamper: "bad", faults: "warn", arming: "on" };

function icon(name) {
  return `<ha-icon icon="${escape(name)}"></ha-icon>`;
}

// ---------------------------------------------------------------- elements

function defineElements() {
  // One dialog for every command and for the event pop-up, shown above the
  // whole page
  class InimSmartLivingDialog extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this.addEventListener("click", (ev) => {
        if (ev.composedPath()[0] === this) this.close();
      });
      this.shadowRoot.addEventListener("click", (ev) => {
        const target = ev.target.closest("[data-id]");
        if (target && !target.disabled) this._onClick?.(target.dataset.id);
      });
      // The code field: what is typed, and Enter for the primary button
      this.shadowRoot.addEventListener("input", (ev) => {
        if (ev.target.matches?.("input.code")) this.oncode?.(ev.target.value);
      });
      this.shadowRoot.addEventListener("keydown", (ev) => {
        if (ev.key !== "Enter" || !ev.target.matches?.("input.code")) return;
        ev.preventDefault();
        const primary = this.shadowRoot.querySelector(".foot button.primary:not([disabled])");
        if (primary) this._onClick?.(primary.dataset.id);
      });
      this._onKey = (ev) => {
        if (ev.key === "Escape") this.close();
      };
    }

    connectedCallback() {
      document.addEventListener("keydown", this._onKey);
    }

    disconnectedCallback() {
      document.removeEventListener("keydown", this._onKey);
    }

    show(html, onClick) {
      this.shadowRoot.innerHTML = `<style>${DIALOG_STYLE}</style>${html}`;
      this._onClick = onClick;
      if (!this.isConnected) document.body.appendChild(this);
      const focus =
        this.shadowRoot.querySelector("input.code") ||
        this.shadowRoot.querySelector("button.primary:not([disabled])") ||
        this.shadowRoot.querySelector("button");
      focus?.focus();
    }

    close() {
      this.remove();
      this.onclose?.();
    }
  }

  // What the cards have in common: the configuration, the panel from the
  // dashboard command, the readiness pushed, rendering when what is shown
  // changes
  class BaseCard extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this.shadowRoot.addEventListener("click", (ev) => this._click(ev));
      this.shadowRoot.addEventListener("change", (ev) => this._change(ev));
    }

    static kind = "";

    setConfig(config) {
      checkConfig(this.constructor.kind, config);
      this._config = { ...config };
      this._panel = undefined;
      this._loading = undefined;
      this._signature = undefined;
      if (this._hass) this._load();
    }

    set hass(hass) {
      const first = !this._hass;
      this._hass = hass;
      if (first && this._config) this._load();
      this._render();
    }

    get hass() {
      return this._hass;
    }

    connectedCallback() {
      this._connected = true;
      this._subscribe();
      this._render(true);
    }

    disconnectedCallback() {
      this._connected = false;
      this._unsubscribe?.();
      this._unsubscribe = undefined;
    }

    getCardSize() {
      return 3;
    }

    get _t() {
      return texts(hassLanguage(this._hass));
    }

    async _load() {
      const config = this._config;
      this._loading = loadLayout(this._hass, config);
      const reply = await this._loading;
      if (config !== this._config) return;
      this._panel = choosePanel(reply, config);
      this._subscribe();
      this._render(true);
    }

    _subscribe() {
      if (this._unsubscribe || !this._connected || !this._panel?.entry_id) return;
      if (!this.constructor.readiness) return;
      this._unsubscribe = subscribeReadiness(this._hass, this._panel.entry_id, (value) => {
        this._readiness = value;
        this._render(true);
      });
    }

    // The entities whose states the card shows
    _entities() {
      return [];
    }

    _render(force = false) {
      if (!this._hass || !this._config || !this._connected) return;
      const states = this._hass.states;
      const signature = this._entities()
        .map((entity) => states[entity])
        .concat([this._hass.locale, this._hass.language]);
      if (
        !force &&
        this._signature &&
        signature.length === this._signature.length &&
        signature.every((value, index) => value === this._signature[index])
      ) {
        return;
      }
      this._signature = signature;
      let body;
      const t = this._t;
      if (this._panel === undefined) body = "";
      else if (this._panel.error) body = `<div class="error">${escape(t[this._panel.error])}</div>`;
      else body = this._body(t);
      // Keep the focus on what had it, by its data-id
      const focused = this.shadowRoot.activeElement?.dataset?.id;
      this.shadowRoot.innerHTML = `<style>${STYLE}${this.constructor.style || ""}</style><ha-card>${body}</ha-card>`;
      if (focused) this.shadowRoot.querySelector(`[data-id="${CSS.escape(focused)}"]`)?.focus();
    }

    _body() {
      return "";
    }

    _click(ev) {
      const target = ev.target.closest("[data-id]");
      if (target && !target.disabled && target.tagName === "BUTTON") this._action(target.dataset.id, target);
    }

    _change(ev) {
      const target = ev.target.closest("input[data-switch]");
      if (!target) return;
      // A restricted viewer bypasses a zone of an armed area with the code
      const zone = Number(target.dataset.zone);
      if (
        !target.checked &&
        zone &&
        isRestricted(this._panel) &&
        zoneInArmedArea(this._panel, zone, this._hass.states)
      ) {
        target.checked = true;
        this._confirm({ kind: "bypass", zone, entity: target.dataset.switch });
        return;
      }
      this._hass.callService("switch", target.checked ? "turn_on" : "turn_off", {
        entity_id: target.dataset.switch,
      });
    }

    _action() {}

    _formatState(stateObj) {
      return typeof this._hass.formatEntityState === "function"
        ? this._hass.formatEntityState(stateObj)
        : stateObj.state;
    }

    _zoneState(number) {
      const zone = listedZones(this._panel).get(number);
      if (!zone) return "";
      return zoneStatus(zone, this._hass.states, this._t, (stateObj) => this._formatState(stateObj)).text;
    }

    _toast(message) {
      this.dispatchEvent(
        new CustomEvent("hass-notification", { detail: { message }, bubbles: true, composed: true })
      );
    }

    // Ask, then send: the confirmation of every command. A restricted
    // viewer's goes through the command message, with the code typed when
    // one is needed; the code lives only here, until the answer or the close.
    _confirm(request) {
      const t = this._t;
      const panel = this._panel;
      const dialog = document.createElement(DIALOG_TAG);
      const state = { zones: undefined, error: "", sending: false, failed: "", code: "" };
      const check = checkMessage(request, panel.entry_id);
      if (!check) state.zones = null;
      let model;
      // The buttons wait for a code, without drawing the field again
      const updateButtons = () => {
        for (const button of model.buttons) {
          const element = dialog.shadowRoot.querySelector(`.foot button[data-id="${button.id}"]`);
          if (element) element.disabled = buttonDisabled(button, model, state);
        }
      };
      const setCode = (value) => {
        state.code = value;
        const input = dialog.shadowRoot.querySelector("input.code");
        if (input && input.value !== value) input.value = value;
        updateButtons();
      };
      dialog.oncode = (value) => setCode(value);
      dialog.onclose = () => {
        state.code = "";
      };
      const send = async (id) => {
        const code = model.code ? state.code : "";
        state.sending = true;
        state.failed = "";
        show();
        try {
          if (sendsCommand(request, panel)) {
            await this._hass.callWS(commandMessage(request, id, panel.entry_id, code));
          } else {
            const call = serviceCall(request, id, panel.entry_id);
            await this._hass.callService(call.domain, call.service, call.data);
          }
          state.code = "";
          dialog.close();
          this._toast(t.sent);
        } catch (err) {
          state.sending = false;
          state.code = "";
          state.failed = errorText(err, t);
          show();
        }
      };
      const show = () => {
        model = confirmation(request, panel, t, {
          zones: state.zones,
          error: state.error,
          zoneState: (number) => this._zoneState(number),
        });
        dialog.show(confirmationHtml(model, state, t), (id) => {
          if (id === "cancel") {
            dialog.close();
          } else if (id.startsWith("key:")) {
            if (state.code.length < 16) setCode(state.code + id.slice(4));
          } else if (id === "del") {
            setCode(state.code.slice(0, -1));
          } else if (id === "clr") {
            setCode("");
          } else {
            send(id);
          }
        });
        setCode(state.code);
      };
      show();
      if (check) {
        this._hass
          .callWS(check)
          .then((reply) => {
            state.zones = reply.zones;
          })
          .catch((err) => {
            state.zones = [];
            state.error = err?.message || String(err);
          })
          .finally(() => {
            if (dialog.isConnected) show();
          });
      }
    }
  }

  function buttonDisabled(button, model, state) {
    if (button.id === "cancel") return false;
    return Boolean(button.disabled || state.sending || (model.code && !state.code));
  }

  // The code field; a keypad for a code of digits
  function codeHtml(model, t) {
    if (!model.code) return "";
    const number = model.code === "number";
    const keys = number
      ? `<div class="keypad">${["1", "2", "3", "4", "5", "6", "7", "8", "9"]
          .map((key) => `<button data-id="key:${key}">${key}</button>`)
          .join("")}<button class="small" data-id="clr">${escape(t.clearCode)}</button><button data-id="key:0">0</button><button class="small" data-id="del" aria-label="${escape(t.deleteDigit)}">${icon("mdi:backspace-outline")}</button></div>`
      : "";
    return `<label class="codef">${escape(t.enterCode)}<input class="code" type="password" autocomplete="off"
      autocapitalize="off" spellcheck="false" maxlength="16" aria-label="${escape(t.code)}"${
        number ? ' inputmode="numeric"' : ""
      }></label>${keys}`;
  }

  function confirmationHtml(model, state, t) {
    const zones = model.zones.length
      ? `<div class="zt">${escape(model.zonesTitle || "")}</div>${model.zones
          .map(
            (zone) => `<div class="zone"><span class="ic ${zone.fate === "bypass" || zone.fate === "delayed" ? "" : "bad"}">${icon("mdi:alert-circle-outline")}</span>
              <div><div>${escape(zone.name)} <span class="sub">${escape([zone.area, zone.state].filter(Boolean).join(" · "))}</span></div>
              <div class="fate ${zone.fate === "bypass" || zone.fate === "delayed" ? "" : "bad"}">${escape(zone.text)}</div></div></div>`
          )
          .join("")}`
      : "";
    const body = [
      zones,
      model.note ? `<div class="note">${escape(model.note)}</div>` : "",
      codeHtml(model, t),
      model.error ? `<div class="error">${escape(model.error)}</div>` : "",
      state.failed ? `<div class="error" role="alert">${escape(state.failed)}</div>` : "",
    ].join("");
    const buttons = model.buttons
      .map(
        (button) =>
          `<button data-id="${button.id}" class="${button.primary ? "primary" : ""}" ${
            buttonDisabled(button, model, state) ? "disabled" : ""
          }>${escape(button.label)}</button>`
      )
      .join("");
    return `<div class="dlg" role="alertdialog" aria-modal="true" aria-labelledby="t">
      <div class="head"><div><h2 id="t">${escape(model.title)}</h2>${
        model.lead ? `<div class="sub">${escape(model.lead)}</div>` : ""
      }</div></div>
      ${body ? `<div class="body">${body}</div>` : ""}
      <div class="foot">${buttons}</div></div>`;
  }

  // ------------------------------------------------------- the panel card

  class InimSmartLivingAlarmCard extends BaseCard {
    static kind = "panel";
    static readiness = true;
    static style = PANEL_STYLE;

    constructor() {
      super();
      this._customOpen = false;
      this._choices = {};
      this._predicted = [];
    }

    static getConfigElement() {
      return editorFor("panel");
    }

    static getStubConfig() {
      return {};
    }

    getCardSize() {
      return 8;
    }

    getGridOptions() {
      return { columns: "full", min_columns: 6 };
    }

    _entities() {
      const panel = this._panel;
      if (!panel || panel.error) return [];
      return [
        panel.alarm_panel,
        panel.active_scenario,
        panel.fault,
        ...(panel.faults || []),
        ...(panel.scenarios || []).map((scenario) => scenario.active),
        ...(panel.areas || []).flatMap((area) => [area.select, area.switch]),
        ...[...listedZones(panel).values()].flatMap((zone) => [zone.included, zone.sensor, zone.tamper]),
      ].filter(Boolean);
    }

    _body(t) {
      const panel = this._panel;
      const states = this._hass.states;
      const alarm = panel.alarm_panel ? states[panel.alarm_panel] : undefined;
      const modes = new Map((panel.areas || []).map((area) => [area.number, areaMode(area, states)]));
      const armed = [...modes].filter(([, mode]) => mode && mode !== "disarm");
      const tone = alarm?.state === "triggered" ? "bad" : armed.length ? "on" : "";
      const activeName = activeScenarioName(panel, states, t);
      const sub = [
        activeName ? fill(t.activeScenario, { name: activeName }) : t.noScenario,
        armed.length
          ? armed.map(([area, mode]) => `${areaName(panel, area, t)} ${t.modeWords[mode]}`).join(", ")
          : t.everyAreaDisarmed,
      ].join(" · ");
      const header = `<div class="row"><span class="ic lg ${tone}">${icon("mdi:shield-home")}</span>
        <div class="grow"><div class="sub">${escape(panel.title)}</div>
        <div class="state">${escape(alarm ? this._formatState(alarm) : t.unavailable)}</div>
        <div class="sub">${escape(sub)}</div></div></div>`;
      const scenarios = (panel.scenarios || []).length
        ? `<div class="scenarios" role="group">${panel.scenarios
            .map((scenario) => {
              const mark = scenarioMark(panel, scenario, this._readiness, states, t);
              return `<button class="big ${mark.active ? "sel" : ""}" data-id="scenario:${scenario.number}"
                aria-pressed="${mark.active}" title="${escape(mark.zones)}">
                <span class="head"><span class="label">${escape(scenarioName(scenario, t))}</span>${
                  mark.active ? `<span class="mark on">${escape(t.active)}</span>` : ""
                }${mark.notReady ? `<span class="mark warn">${escape(t.notReady)}</span>` : ""}</span>
                <span class="what">${escape(scenarioSummary(panel, scenario, t))}</span>${
                  mark.notReady ? `<span class="why">${escape(mark.zones)}</span>` : ""
                }</button>`;
            })
            .join("")}</div>`
        : "";
      return `<div class="top"><div class="main">${header}${scenarios}</div>
        <div class="aside">${this._notReadyBox(t)}${this._faultsBox(t)}${this._bypassedBox(t)}${this._commands(t)}</div></div>
        ${this._custom(t)}`;
    }

    _notReadyBox(t) {
      // Only while an area is disarmed: armed areas are left out
      if (!this._readiness || !Object.keys(this._readiness.areas || {}).length) return "";
      const zones = notReadyAway(this._panel, this._readiness, t);
      if (!zones.length) return `<div class="box ok">${escape(t.everyZoneReady)}</div>`;
      const title = zones.length === 1 ? t.zoneNotReadyAway : fill(t.zonesNotReadyAway, { count: zones.length });
      return `<div class="box warn"><div class="title">${escape(title)}</div><div>${escape(
        zones.map((zone) => `${zone.name} (${zone.areas.join(", ")})`).join(", ")
      )}</div></div>`;
    }

    _faultsBox(t) {
      const panel = this._panel;
      const states = this._hass.states;
      if (!panel.fault || !states[panel.fault]) return "";
      if (states[panel.fault].state !== "on") return `<div class="box ok">${escape(t.noFaults)}</div>`;
      const names = (panel.faults || [])
        .filter((entity) => states[entity]?.state === "on")
        .map((entity) => this._entityName(states[entity]));
      return `<div class="box bad"><div class="title">${escape(t.faults)}</div><div>${escape(names.join(", "))}</div></div>`;
    }

    _entityName(stateObj) {
      const name = String(stateObj.attributes.friendly_name || stateObj.entity_id);
      const title = this._panel.title;
      return name.startsWith(`${title} `) ? name.slice(title.length + 1) : name;
    }

    _bypassedBox(t) {
      const zones = bypassedZones(this._panel, this._hass.states, this._readiness, t);
      const rows = zones.length
        ? zones
            .map((zone) => {
              const note = zone.refused ? t.reincludeRefused : zone.reinclude ? t.reincludeOnDisarm : "";
              return `<div class="row"><span class="grow">${escape(zone.name)} <span class="small">${escape(
                [zone.area, note].filter(Boolean).join(" · ")
              )}</span></span>${
                zone.switch ? `<button class="mb" data-id="include:${escape(zone.switch)}">${escape(t.include)}</button>` : ""
              }</div>`;
            })
            .join("")
        : `<div class="small">${escape(t.noBypassed)}</div>`;
      const title = zones.length ? `${t.bypassedZones} (${zones.length})` : t.bypassedZones;
      return `<div class="list"><div class="title" style="font-size:13px">${escape(title)}</div>${rows}</div>`;
    }

    _commands(t) {
      const commands = this._panel.commands || {};
      return [
        [commands.stop_sirens, "sirens", "mdi:alarm-light-off-outline", t.stopSirens, "warn"],
        [commands.clear_call_queue, "calls", "mdi:phone-cancel-outline", t.clearCalls, ""],
      ]
        .filter(([entity]) => entity)
        .map(
          ([, id, name, label, tone]) =>
            `<button class="side" data-id="${id}"><span class="ic tiny ${tone}">${icon(name)}</span>${escape(label)}</button>`
        )
        .join("");
    }

    _custom(t) {
      const panel = this._panel;
      const fold = `<button class="mb fold" data-id="fold" aria-expanded="${this._customOpen}">${escape(
        t.customScenario
      )}${icon(this._customOpen ? "mdi:chevron-up" : "mdi:chevron-down")}</button>`;
      if (!this._customOpen) return fold;
      const states = this._hass.states;
      const areas = (panel.areas || []).filter((area) => area.operable !== false);
      const plan = areas
        .map((area) => {
          const now = areaMode(area, states);
          const chosen = this._choices[area.number] || "keep";
          const buttons = ["keep", ...MODES]
            .map(
              (mode) =>
                `<button class="mb ${chosen === mode ? "sel" : ""}" aria-pressed="${chosen === mode}"
                  data-id="choose:${area.number}:${mode}">${escape(t.modes[mode])}</button>`
            )
            .join("");
          return `<div><div class="head"><span class="name">${escape(areaName(panel, area.number, t))}</span>
            <span class="small">${escape(fill(t.now, { state: areaStateText(now, t).toLowerCase() }))}</span></div>
            <div class="modes">${buttons}</div></div>`;
        })
        .join("");
      const changes = this._changes();
      const count = Object.keys(changes).length;
      const listed = listedZones(panel);
      const zones = count
        ? this._predicted.length
          ? this._predicted
              .map((number) => {
                const facts = zoneFacts(panel, number);
                const zone = listed.get(number);
                const tags = [
                  facts?.delayed ? t.delayed : "",
                  facts?.unbypassable ? t.cantBypass : facts && !facts.operable ? t.notInCode : "",
                ].filter(Boolean);
                const included = zone?.included ? states[zone.included]?.state : undefined;
                const locked = !zone?.included || facts?.unbypassable || (facts && !facts.operable);
                return `<div class="row"><span class="ic tiny warn">${icon("mdi:alert-circle-outline")}</span>
                  <div class="grow">${escape(zoneName(panel, number, t))}<div class="small">${escape(
                    [(facts?.areas || []).map((area) => areaName(panel, area, t)).join(", "), this._zoneState(number), ...tags]
                      .filter(Boolean)
                      .join(" · ")
                  )}</div></div>${
                    zone?.included
                      ? `<label class="tick"><input type="checkbox" data-switch="${escape(zone.included)}" data-zone="${zone.number}" ${
                          included === "on" ? "checked" : ""
                        } ${locked ? "disabled" : ""}>${escape(t.included)}</label>`
                      : ""
                  }</div>`;
              })
              .join("")
          : `<div class="box ok" style="align-self:flex-start">${escape(t.everyZoneReady)}</div>`
        : "";
      return `${fold}<div class="custom"><div class="sub">${escape(t.customLead)}</div>
        <div class="plan">${plan}</div>
        <div class="bottom"><div class="zones">${
          count ? `<div class="name" style="font-size:13px">${escape(t.zonesNotReady)}</div>${zones}<div class="small">${escape(t.predicted)}</div>` : ""
        }</div>
        <div class="go"><div class="sub">${escape(count ? changesText(panel, changes, t) : t.noArea)}</div>
        <button class="primary" data-id="send" ${count ? "" : "disabled"}>${escape(
          count === 1 ? t.sendToOne : fill(t.sendTo, { count })
        )}</button></div></div></div>`;
    }

    _changes() {
      return Object.fromEntries(Object.entries(this._choices).filter(([, mode]) => mode !== "keep"));
    }

    // The live list of Custom scenario: the prediction for the choices
    async _predict() {
      const changes = this._changes();
      const asked = JSON.stringify(changes);
      this._asked = asked;
      if (!Object.keys(changes).length) {
        this._predicted = [];
        this._render(true);
        return;
      }
      try {
        const reply = await this._hass.callWS({
          type: WS_PREDICT,
          entry_id: this._panel.entry_id,
          area_modes: stringKeys(changes),
        });
        if (this._asked !== asked) return;
        this._predicted = reply.zones || [];
      } catch (_err) {
        this._predicted = [];
      }
      this._render(true);
    }

    set _readiness(value) {
      this.__readiness = value;
      if (this._customOpen && Object.keys(this._changes()).length) this._predict();
    }

    get _readiness() {
      return this.__readiness;
    }

    _action(id) {
      const panel = this._panel;
      const [kind, first, second] = id.split(":");
      if (kind === "scenario") {
        const scenario = panel.scenarios.find((item) => item.number === Number(first));
        const mark = scenarioMark(panel, scenario, this._readiness, this._hass.states, this._t);
        if (scenario && !mark.active) this._confirm({ kind: "scenario", scenario });
      } else if (kind === "include") {
        this._hass.callService("switch", "turn_on", { entity_id: id.slice("include:".length) });
      } else if (kind === "sirens") {
        this._confirm({ kind: "sirens", entity: panel.commands.stop_sirens });
      } else if (kind === "calls") {
        this._confirm({ kind: "calls", entity: panel.commands.clear_call_queue });
      } else if (kind === "fold") {
        this._customOpen = !this._customOpen;
        this._render(true);
        if (this._customOpen) this._predict();
      } else if (kind === "choose") {
        this._choices = { ...this._choices, [first]: second };
        this._render(true);
        this._predict();
      } else if (kind === "send") {
        const modes = this._changes();
        const now = Object.fromEntries(
          (panel.areas || []).map((area) => [area.number, areaMode(area, this._hass.states)])
        );
        this._confirm({ kind: "areas", modes, now });
      }
    }
  }

  // -------------------------------------------------------- the area card

  class InimSmartLivingAreaCard extends BaseCard {
    static kind = "area";
    static readiness = true;

    static getConfigElement() {
      return editorFor("area");
    }

    static getStubConfig() {
      return { area: 1 };
    }

    getCardSize() {
      return 2;
    }

    getGridOptions() {
      return { columns: 12, min_columns: 6 };
    }

    get _area() {
      return (this._panel?.areas || []).find((area) => area.number === Number(this._config.area));
    }

    _entities() {
      const area = this._area;
      return area ? [area.select, area.switch, area.alarm, area.tamper, area.alarm_memory].filter(Boolean) : [];
    }

    _body(t) {
      const area = this._area;
      if (!area) return `<div class="error">${escape(fill(t.areaNotFound, { number: this._config.area }))}</div>`;
      const states = this._hass.states;
      const mode = areaMode(area, states);
      const on = (entity) => entity && states[entity]?.state === "on";
      const marks = [
        [area.alarm, "alarm", t.alarm],
        [area.tamper, "bad", t.tamper],
        [area.alarm_memory, "warn", t.alarmMemory],
      ]
        .filter(([entity]) => on(entity))
        .map(([, tone, label]) => `<span class="mark ${tone}">${escape(label)}</span>`)
        .join("");
      const tone = on(area.alarm) ? "bad" : mode && mode !== "disarm" ? "on" : "";
      const disabled = mode === null || area.operable === false;
      const buttons = MODES.map(
        (item) =>
          `<button class="mb ${mode === item ? "sel" : ""}" aria-pressed="${mode === item}" data-id="mode:${item}"
            ${disabled ? "disabled" : ""}>${escape(t.modes[item])}</button>`
      ).join("");
      const zones = mode === "disarm" ? this._readiness?.areas?.[String(area.number)] || [] : [];
      const hint = zones.length
        ? `<div class="small warn">${escape(
            fill(t.notReadyToArm, { zones: joinNames(zones.map((zone) => zoneName(this._panel, zone, t)), t) })
          )}</div>`
        : "";
      return `<div class="row"><span class="ic ${tone}">${icon(mode && mode !== "disarm" ? "mdi:shield-lock" : "mdi:shield-off-outline")}</span>
        <div class="grow"><div class="name">${escape(areaName(this._panel, area.number, t))}</div>
        <div class="sub">${escape(areaStateText(mode, t))}</div></div><div class="marks">${marks}</div></div>
        <div class="modes">${buttons}</div>${hint}`;
    }

    _action(id) {
      const [kind, mode] = id.split(":");
      if (kind !== "mode") return;
      const area = this._area;
      const now = areaMode(area, this._hass.states);
      if (mode === now) return;
      this._confirm({ kind: "areas", modes: { [area.number]: mode }, now: { [area.number]: now } });
    }
  }

  // ------------------------------------------------------- the zones card

  class InimSmartLivingZonesCard extends BaseCard {
    static kind = "zones";
    static style = ZONES_STYLE;

    static getConfigElement() {
      return editorFor("zones");
    }

    static getStubConfig() {
      return { area: 1 };
    }

    getCardSize() {
      return 1 + zonesOfCard(this._panel || {}, this._config || {}).length;
    }

    getGridOptions() {
      return { columns: 12, min_columns: 6 };
    }

    _entities() {
      if (!this._panel || this._panel.error) return [];
      return zonesOfCard(this._panel, this._config).flatMap((zone) =>
        [zone.sensor, zone.included, zone.tamper, zone.alarm_memory].filter(Boolean)
      );
    }

    _body(t) {
      const panel = this._panel;
      const states = this._hass.states;
      const zones = zonesOfCard(panel, this._config);
      const options = timeOptions(this._hass);
      const now = new Date();
      let open = 0;
      const rows = zones
        .map((zone) => {
          const status = zoneStatus(zone, states, t, (stateObj) => this._formatState(stateObj));
          if (status.open) open += 1;
          const facts = zoneFacts(panel, zone.number);
          const locked = facts && (facts.unbypassable || !facts.operable);
          const text = [fill(t.zoneState, { number: zone.number, state: status.text })]
            .concat(locked ? [facts.unbypassable ? t.cantBypass : t.notInCode] : [])
            .join(" · ");
          const changed = lastChangedText(zoneLastChanged(zone, states), now, options, t);
          const included = zone.included ? states[zone.included]?.state : undefined;
          return `<div class="row" style="min-height:44px"><span class="ic ${status.tone}">${icon(
            zoneIcon(zone.sensor ? states[zone.sensor] : undefined)
          )}</span><div class="grow"><div class="name" style="font-size:14px">${escape(zoneName(panel, zone.number, t))}</div>
            <div class="small ${status.tone}">${escape(text)}</div>${
              changed ? `<div class="small">${escape(changed)}</div>` : ""
            }</div>${
              zone.included
                ? `<label class="tick"><input type="checkbox" data-switch="${escape(zone.included)}" data-zone="${zone.number}"
                    ${included === "on" ? "checked" : ""} ${locked || !included || included === "unavailable" ? "disabled" : ""}>${escape(t.included)}</label>`
                : ""
            }</div>`;
        })
        .join("");
      const title =
        this._config.title ??
        (this._config.area !== undefined ? areaName(panel, this._config.area, t) : t.zones);
      const count = [zones.length === 1 ? t.oneZone : fill(t.zoneCount, { count: zones.length })]
        .concat(open ? [fill(t.openCount, { count: open })] : [])
        .join(" · ");
      return `<div class="row sub"><span class="grow name">${escape(title)}</span><span>${escape(
        count
      )}</span></div><div class="zwrap"><div class="zones" style="--rows: ${zoneColumnRows(zones.length)}">${rows}</div></div>`;
    }
  }

  // ------------------------------------------------------ the events card

  class InimSmartLivingEventsCard extends BaseCard {
    static kind = "events";
    static style = EVENTS_STYLE;

    constructor() {
      super();
      this._filter = "all";
      this._page = 0;
    }

    static getConfigElement() {
      return editorFor("events");
    }

    // The page size chosen with the dropdown is kept in this browser, for
    // this card (its dashboard and event log sensor); the card's page_size
    // option, else 10, until one is chosen
    get _sizeKey() {
      const where = typeof location === "undefined" ? "" : location.pathname;
      return `${DOMAIN}.events_page_size.${where}.${this._entity}`;
    }

    get _pageSize() {
      let kept = null;
      try {
        kept = localStorage.getItem(this._sizeKey);
      } catch (_err) {
        kept = null;
      }
      return pageSize(kept ?? this._config.page_size);
    }

    _setPageSize(value) {
      try {
        localStorage.setItem(this._sizeKey, String(pageSize(value)));
      } catch (_err) {
        // Not kept (storage not available): the card's option stays
      }
      this._page = 0;
      this._render(true);
    }

    _change(ev) {
      const select = ev.target.closest("select[data-size]");
      if (select) this._setPageSize(select.value);
    }

    static getStubConfig() {
      return {};
    }

    getCardSize() {
      return 8;
    }

    getGridOptions() {
      return { columns: "full", min_columns: 6 };
    }

    get _entity() {
      return this._config.entity || this._panel?.event_log;
    }

    _entities() {
      return this._entity ? [this._entity] : [];
    }

    get _events() {
      return this._hass.states[this._entity]?.attributes?.event_log || [];
    }

    _body(t) {
      const options = timeOptions(this._hass);
      const events = this._events;
      // The pop-up walks the whole filtered log; the table shows one page
      this._shown = filteredEvents(events, this._filter, this._panel);
      const size = this._pageSize;
      const range = pageOf(this._shown.length, this._page, size);
      this._page = range.page;
      const days = eventDays(events, this._filter, this._panel, new Date(), options, t, range);
      const chips = ["all", ...EVENT_GROUPS]
        .map(
          (group) =>
            `<button class="mb ${this._filter === group ? "sel" : ""}" aria-pressed="${this._filter === group}"
              data-id="filter:${group}">${escape(group === "all" ? t.all : t.groups[group])}</button>`
        )
        .join("");
      const rows = days
        .map(
          (day) =>
            `<div class="day">${escape(day.label)}</div>${day.rows
              .map(
                (row) => `<button class="ev ${row.ended ? "ended" : ""}" data-id="event:${row.index}">
                  <span class="time">${escape(row.time)}</span>
                  <span class="what"><span class="ic tiny ${row.ended ? "" : GROUP_TONES[row.group] || ""}">${icon(
                    GROUP_ICONS[row.group] || "mdi:information-outline"
                  )}</span>${escape(row.event)}</span>
                  <span class="where">${escape(row.where)}</span><span class="who">${escape(row.who)}</span>
                  <span class="how">${escape(row.how)}</span>
                  <span class="chev">${icon("mdi:chevron-right")}</span></button>`
              )
              .join("")}`
        )
        .join("");
      const empty = !events.length ? t.noEvents : !days.length ? t.noGroupEvents : "";
      return `<div class="row"><span class="grow title">${escape(t.events)}</span><span class="small">${escape(
        t.eventsHint
      )}</span></div><div class="chips" role="group">${chips}</div>${
        empty
          ? `<div class="empty">${escape(empty)}</div>`
          : `<div class="table"><div class="evhead"><span>${escape(t.time)}</span><span>${escape(t.event)}</span>
            <span>${escape(t.where)}</span><span>${escape(t.who)}</span><span>${escape(t.how)}</span><span></span></div>${rows}</div>`
      }${events.length ? this._pager(t, range, size) : ""}`;
    }

    _pager(t, range, size) {
      const sizes = PAGE_SIZES.map(
        (item) => `<option value="${item}" ${item === size ? "selected" : ""}>${item}</option>`
      ).join("");
      return `<div class="pager"><label class="small">${escape(t.perPage)}
          <select data-size aria-label="${escape(t.pageSizePicker)}">${sizes}</select></label>
        <span class="grow"></span><span class="small">${escape(pageRangeText(range, t))}</span>
        <button class="mb nav" data-id="page:newer" aria-label="${escape(t.newerPage)}" ${
          range.page <= 0 ? "disabled" : ""
        }>${icon("mdi:chevron-left")}</button>
        <button class="mb nav" data-id="page:older" aria-label="${escape(t.olderPage)}" ${
          range.page >= range.pages - 1 ? "disabled" : ""
        }>${icon("mdi:chevron-right")}</button></div>`;
    }

    _action(id) {
      const [kind, value] = id.split(":");
      if (kind === "filter") {
        this._filter = value;
        this._page = 0;
        this._render(true);
      } else if (kind === "page") {
        this._page += value === "older" ? 1 : -1;
        this._render(true);
      } else if (kind === "event") {
        this._open(Number(value));
      }
    }

    // The event pop-up, with Newer and Older among the events shown
    _open(index) {
      const t = this._t;
      const dialog = document.createElement(DIALOG_TAG);
      let current = index;
      const show = () => {
        const event = this._events[current];
        if (!event) {
          dialog.close();
          return;
        }
        const details = eventDetails(event, this._panel, timeOptions(this._hass), t);
        const position = this._shown.indexOf(current);
        const tone = details.ended ? "plain" : GROUP_TONES[details.group] || "plain";
        dialog.show(
          `<div class="dlg" role="dialog" aria-modal="true" aria-labelledby="t">
            <div class="head"><span class="ic big ${tone}">${icon(GROUP_ICONS[details.group] || "mdi:information-outline")}</span>
            <div style="flex:1;min-width:0"><h2 id="t">${escape(details.title)}</h2><div class="sub">${escape(details.when)}</div></div>
            <button class="x" data-id="close" aria-label="${escape(t.close)}">${icon("mdi:close")}</button></div>
            <dl>${details.rows.map((row) => `<dt>${escape(row.label)}</dt><dd>${escape(row.value)}</dd>`).join("")}</dl>
            ${technicalSection(details.technical, t)}
            <div class="foot split"><div class="left">
              <button data-id="newer" ${position <= 0 ? "disabled" : ""}>${escape(t.newer)}</button>
              <button data-id="older" ${position < 0 || position >= this._shown.length - 1 ? "disabled" : ""}>${escape(t.older)}</button></div>
              <button class="primary" data-id="close">${escape(t.close)}</button></div></div>`,
          (id) => {
            if (id === "close") dialog.close();
            else if (id === "newer") current = this._shown[position - 1];
            else if (id === "older") current = this._shown[position + 1];
            if (id !== "close") show();
          }
        );
      };
      show();
    }
  }

  // ----------------------------------------------------------- the editor

  // The visual editor: the panel (with several panels) and the area; the
  // rest in YAML
  class InimSmartLivingCardEditor extends HTMLElement {
    setConfig(config) {
      this._config = { ...config };
      this._render();
    }

    set hass(hass) {
      const first = !this._hass;
      this._hass = hass;
      if (first) this._load();
      else if (this._form) this._form.hass = hass;
    }

    async _load() {
      try {
        this._panels = (await this._hass.callWS({ type: WS_DASHBOARD })).panels || [];
      } catch (_err) {
        this._panels = [];
      }
      this._render();
    }

    _render() {
      if (!this._hass || !this._config || !this._panels) return;
      const t = texts(hassLanguage(this._hass));
      const kind = this.kind;
      const schema = [];
      if (this._panels.length > 1) {
        schema.push({
          name: "entry_id",
          selector: {
            select: {
              mode: "dropdown",
              options: this._panels.map((panel) => ({ value: panel.entry_id, label: panel.title })),
            },
          },
        });
      }
      const panel = choosePanel({ panels: this._panels }, this._config);
      if ((kind === "area" || (kind === "zones" && this._config.zones === undefined)) && !panel.error) {
        schema.push({
          name: "area",
          selector: {
            select: {
              mode: "dropdown",
              options: (panel.areas || []).map((area) => ({
                value: String(area.number),
                label: areaName(panel, area.number, t),
              })),
            },
          },
        });
      }
      if (kind === "zones") schema.push({ name: "title", selector: { text: {} } });
      if (kind === "events") {
        schema.push({
          name: "page_size",
          selector: {
            select: {
              mode: "dropdown",
              options: PAGE_SIZES.map((size) => ({ value: String(size), label: String(size) })),
            },
          },
        });
      }
      if (!this._form) {
        this._form = document.createElement("ha-form");
        this._form.computeLabel = (item) =>
          ({ entry_id: t.panelPicker, area: t.areaPicker, title: t.titlePicker, page_size: t.pageSizePicker })[
            item.name
          ];
        this._form.addEventListener("value-changed", (ev) => this._changed(ev.detail.value));
        this._note = document.createElement("p");
        this.replaceChildren(this._form, this._note);
      }
      this._note.textContent = this._panels.length > 1 ? t.yamlOnly : `${t.onePanel} ${t.yamlOnly}`;
      this._form.hass = this._hass;
      this._form.schema = schema;
      this._form.data = {
        ...this._config,
        ...(this._config.area !== undefined ? { area: String(this._config.area) } : {}),
        ...(this._config.page_size !== undefined ? { page_size: String(this._config.page_size) } : {}),
      };
    }

    _changed(value) {
      const config = { ...this._config, ...value };
      if (config.area !== undefined && config.area !== "") config.area = Number(config.area);
      if (config.page_size !== undefined && config.page_size !== "") config.page_size = Number(config.page_size);
      for (const key of ["entry_id", "title", "area", "page_size"]) {
        if (config[key] === "" || config[key] === undefined) delete config[key];
      }
      this._config = config;
      this.dispatchEvent(new CustomEvent("config-changed", { detail: { config }, bubbles: true, composed: true }));
    }
  }

  function editorFor(kind) {
    const editor = document.createElement(EDITOR_TAG);
    editor.kind = kind;
    return editor;
  }

  const define = (tag, element) => {
    if (!customElements.get(tag)) customElements.define(tag, element);
  };
  define(DIALOG_TAG, InimSmartLivingDialog);
  define(EDITOR_TAG, InimSmartLivingCardEditor);
  define(CARDS.panel, InimSmartLivingAlarmCard);
  define(CARDS.area, InimSmartLivingAreaCard);
  define(CARDS.zones, InimSmartLivingZonesCard);
  define(CARDS.events, InimSmartLivingEventsCard);

  // In the card picker
  const t = texts(document.documentElement.lang);
  window.customCards = window.customCards || [];
  for (const [kind, name, description] of [
    ["panel", t.panelCard, t.panelCardDescription],
    ["area", t.areaCard, t.areaCardDescription],
    ["zones", t.zonesCard, t.zonesCardDescription],
    ["events", t.eventsCard, t.eventsCardDescription],
  ]) {
    if (!window.customCards.some((card) => card.type === CARDS[kind])) {
      window.customCards.push({ type: CARDS[kind], name, description, preview: false, documentationURL: DOCUMENTATION });
    }
  }
}

if (typeof window !== "undefined" && typeof customElements !== "undefined") {
  defineElements();
}
