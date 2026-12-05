// Inim SmartLiving dashboard: a Home Assistant dashboard strategy.
//
// Each time the dashboard opens, generate() asks the integration for each
// panel's entities (the inim_smartliving_alarm/dashboard websocket command)
// and lays them out: one sections view per panel. It only lays out what the
// command returns. Plain JavaScript without a build step or imports; loaded
// by the integration itself. Used as:
//
//   strategy:
//     type: custom:inim-smartliving
//     entry_id: ...   (optional: one panel only)

export const STRATEGY = "inim-smartliving";
export const WS_TYPE = "inim_smartliving_alarm/dashboard";
const STRATEGY_TAG = `ll-strategy-dashboard-${STRATEGY}`;
const EDITOR_TAG = "inim-smartliving-strategy-editor";
// The Dashboard page of the documentation version the manifest links to
const DOCUMENTATION =
  "https://matteoraf.github.io/ha-inim_smartliving_alarm_panel/dev/dashboard/";
const ALL_PANELS = "all";

export const TEXTS = {
  en: {
    name: "Inim SmartLiving",
    description:
      "Your alarm panel's areas, zones, scenarios, outputs and events, laid out from the integration and kept up to date with its options.",
    dashboardTitle: "Alarm",
    panel: "Panel",
    scenarios: "Scenarios",
    areas: "Areas",
    zones: "Zones",
    otherZones: "Other zones",
    outputs: "Outputs and climate",
    faults: "Faults",
    events: "Panel events",
    area: "Area",
    scenario: "Scenario",
    included: "Included",
    noFaults: "No faults",
    confirmStopSirens: "Stop the sirens and reset the alarms?",
    confirmClearCalls: "Clear the calls the panel still has to make?",
    confirmScenario: "Activate scenario {name}?",
    time: "Time",
    event: "Event",
    where: "Where",
    who: "Who",
    how: "How",
    today: "Today",
    yesterday: "Yesterday",
    dateFormat: "%d/%m/%Y",
    noEvents: "No events yet.",
    noPanels:
      "No Inim SmartLiving panel is loaded. Add the integration, or check that it is set up, then open this dashboard again.",
    panelNotFound:
      "The panel this dashboard shows is not set up any more. Pick another one in the dashboard's settings.",
    panelPicker: "Panel",
    allPanels: "All panels",
    onePanel:
      "This dashboard shows your panel. With several panels, you can choose one here.",
  },
  it: {
    name: "Inim SmartLiving",
    description:
      "Aree, zone, scenari, uscite ed eventi della centrale, disposti dall'integrazione e aggiornati con le sue opzioni.",
    dashboardTitle: "Allarme",
    panel: "Centrale",
    scenarios: "Scenari",
    areas: "Aree",
    zones: "Zone",
    otherZones: "Altre zone",
    outputs: "Uscite e clima",
    faults: "Guasti",
    events: "Eventi della centrale",
    area: "Area",
    scenario: "Scenario",
    included: "Inclusa",
    noFaults: "Nessun guasto",
    confirmStopSirens: "Fermare le sirene e azzerare gli allarmi?",
    confirmClearCalls: "Cancellare le chiamate che la centrale deve ancora fare?",
    confirmScenario: "Attivare lo scenario {name}?",
    time: "Ora",
    event: "Evento",
    where: "Dove",
    who: "Chi",
    how: "Come",
    today: "Oggi",
    yesterday: "Ieri",
    dateFormat: "%d/%m/%Y",
    noEvents: "Ancora nessun evento.",
    noPanels:
      "Nessuna centrale Inim SmartLiving è caricata. Aggiungi l'integrazione, o controlla che sia configurata, poi apri di nuovo questa plancia.",
    panelNotFound:
      "La centrale mostrata da questa plancia non è più configurata. Scegline un'altra nelle impostazioni della plancia.",
    panelPicker: "Centrale",
    allPanels: "Tutte le centrali",
    onePanel:
      "Questa plancia mostra la tua centrale. Con più centrali puoi sceglierne una qui.",
  },
};

/** The texts in a language ("it", "it-IT"); English for any other. */
export function texts(language) {
  const code = String(language || "en").toLowerCase().split("-")[0];
  return TEXTS[code] || TEXTS.en;
}

function hassLanguage(hass) {
  return hass?.locale?.language || hass?.language || "en";
}

// Whether Home Assistant is version year.month or later (its frontend comes
// with it)
function versionAtLeast(hass, year, month) {
  const [major, minor] = String(hass?.config?.version || "")
    .split(".")
    .map(Number);
  return major > year || (major === year && minor >= month);
}

// ------------------------------------------------------------------ names
//
// Cards of entities show the entity's own name (translated by Home Assistant,
// or as the user renamed it); these texts name the panel's own items
// (scenarios, areas) and what has no entity.

// The entity's name without the panel's (device) name in front, where the
// frontend can show it (Home Assistant 2026.4 and later); before, the card
// shows the entity's full name
function entityNaming(hass) {
  return typeof hass?.formatEntityName === "function"
    ? { name: { type: "entity" } }
    : {};
}

function areaName(area, t) {
  return area.label || `${t.area} ${area.number}`;
}

function scenarioName(scenario, t) {
  return scenario.label || `${t.scenario} ${scenario.number}`;
}

// ------------------------------------------------------------------ cards

function heading(text, icon) {
  return { type: "heading", heading: text, ...(icon ? { icon } : {}) };
}

function subheading(text, badges) {
  return {
    type: "heading",
    heading_style: "subtitle",
    heading: text,
    ...(badges && badges.length ? { badges } : {}),
  };
}

function whileOn(entity) {
  return [{ condition: "state", entity, state: "on" }];
}

// Presses a button after asking with the text
function press(entity, text) {
  return {
    action: "perform-action",
    perform_action: "button.press",
    target: { entity_id: entity },
    confirmation: { text },
  };
}

// A badge of an area's heading, shown only while its sensor is on
function areaBadge(entity, color, named) {
  return {
    type: "entity",
    entity,
    ...named,
    show_icon: true,
    show_state: true,
    state_content: "name",
    color,
    visibility: whileOn(entity),
  };
}

// The alarm panel card's buttons: the modes the alarm panel entity supports
const ALARM_MODES = [
  ["arm_home", 1],
  ["arm_away", 2],
  ["arm_night", 4],
  ["arm_vacation", 32],
  ["arm_custom_bypass", 16],
];

function alarmStates(hass, entity) {
  const features = hass?.states?.[entity]?.attributes?.supported_features;
  if (typeof features !== "number") return undefined;
  const states = ALARM_MODES.filter(([, bit]) => features & bit).map(
    ([mode]) => mode
  );
  return states.length ? states : undefined;
}

// A scenario's icon from what it does to the areas
function scenarioIcon(actions) {
  const modes = Object.values(actions || {});
  if (modes.some((mode) => ["total", "partial", "instant"].includes(mode))) {
    return "mdi:shield-lock-outline";
  }
  if (modes.includes("disarm")) return "mdi:shield-off-outline";
  return "mdi:play-box-outline";
}

// The events of the event log sensor as a table per day, newest first
function eventsMarkdown(entity, t) {
  const quoted = (text) => `'${String(text).replace(/'/g, "\\'")}'`;
  return [
    `{%- set events = state_attr(${quoted(entity)}, 'event_log') or [] %}`,
    `{%- if not events %}${t.noEvents}{% endif %}`,
    "{%- set ns = namespace(day=none) %}",
    "{%- for e in events %}",
    "{%- set at = as_local(as_datetime(e.timestamp)) %}",
    "{%- if at.date() != ns.day %}",
    "{%- set ns.day = at.date() %}",
    "",
    "",
    `**{{ ${quoted(t.today)} if ns.day == now().date() else (${quoted(t.yesterday)} if ns.day == (now() - timedelta(days=1)).date() else at.strftime(${quoted(t.dateFormat)})) }}**`,
    "",
    `| ${t.time} | ${t.event} | ${t.where} | ${t.who} | ${t.how} |`,
    "|---|---|---|---|---|",
    "{%- endif %}",
    "{%- set areas = e.get('affected_areas', '') %}",
    "{%- set where = [e.get('zone'), e.get('scenario'), e.get('keypad'), e.get('reader'), e.get('expander'), e.get('siren'), e.get('timer'), e.get('phone_number'), areas if areas != 'None' else ''] | select | join(', ') %}",
    "| {{ at.strftime('%H:%M') }} | {{ e.description_local }} | {{ where }} | {{ e.get('authorized_by', '') }} | {{ e.get('device', '') }} |",
    "{%- endfor %}",
  ].join("\n");
}

// ---------------------------------------------------------------- sections

function panelSection(panel, hass, t, named) {
  const cards = [];
  if (panel.alarm_panel) {
    const states = alarmStates(hass, panel.alarm_panel);
    cards.push({
      type: "alarm-panel",
      entity: panel.alarm_panel,
      ...named,
      ...(states ? { states } : {}),
    });
  }
  const commands = panel.commands || {};
  const buttons = [
    [commands.stop_sirens, "mdi:alarm-light-off", t.confirmStopSirens],
    [commands.clear_call_queue, "mdi:phone-cancel", t.confirmClearCalls],
  ];
  for (const [entity, icon, question] of buttons) {
    if (!entity) continue;
    const action = press(entity, question);
    cards.push({
      type: "tile",
      entity,
      ...named,
      icon,
      hide_state: true,
      vertical: false,
      tap_action: action,
      icon_tap_action: action,
      grid_options: { columns: 12 },
    });
  }
  return cards.length ? [heading(t.panel, "mdi:shield-home"), ...cards] : null;
}

function scenariosSection(panel, t) {
  const scenarios = panel.scenarios || [];
  if (!scenarios.length) return null;
  return [
    heading(t.scenarios, "mdi:play-box-multiple-outline"),
    // Two per row, named as on the panel; each tile shows the scenario's
    // active sensor (lit while the scenario is the active one) and presses
    // its button
    ...scenarios.map((scenario) => {
      const action = press(
        scenario.button,
        t.confirmScenario.replace("{name}", scenario.label || String(scenario.number))
      );
      return {
        type: "tile",
        entity: scenario.active || scenario.button,
        name: scenarioName(scenario, t),
        icon: scenarioIcon(scenario.actions),
        hide_state: true,
        tap_action: action,
        icon_tap_action: action,
      };
    }),
  ];
}

// The area's arming modes as buttons, the current one highlighted: the
// select options feature's button style (Home Assistant 2026.10 and later)
function areaModesTile(area, t) {
  return {
    type: "tile",
    entity: area.select,
    name: areaName(area, t),
    features: [{ type: "select-options", style: "buttons" }],
    grid_options: { columns: 12 },
  };
}

// Before 2026.10: the area with its mode, and below it one button per mode
function areaModeButtons(area, hass, t) {
  const stateObj = hass?.states?.[area.select];
  const options = stateObj?.attributes?.options || [];
  const label = (option) =>
    typeof hass?.formatEntityState === "function"
      ? hass.formatEntityState(stateObj, option)
      : option;
  return [
    {
      type: "tile",
      entity: area.select,
      name: areaName(area, t),
      grid_options: { columns: 12 },
    },
    ...options.map((option) => ({
      type: "button",
      name: label(option),
      show_name: true,
      show_icon: false,
      tap_action: {
        action: "perform-action",
        perform_action: "select.select_option",
        target: { entity_id: area.select },
        data: { option },
      },
      grid_options: { columns: 12 / Math.min(options.length, 4), rows: 1 },
    })),
  ];
}

function areasSection(panel, hass, t, named) {
  const areas = panel.areas || [];
  if (!areas.length) return null;
  const cards = [heading(t.areas, "mdi:home-group")];
  const buttonStyle = versionAtLeast(hass, 2026, 10);
  for (const area of areas) {
    // The area's name with its alarm, tamper and alarm memory sensors,
    // shown while on, then its arming mode. A tile's first line is always a
    // name (the mode can only be its second line), so the tile repeats the
    // area's name.
    const badges = [
      [area.alarm, "red"],
      [area.tamper, "orange"],
      [area.alarm_memory, "amber"],
    ]
      .filter(([entity]) => entity)
      .map(([entity, color]) => areaBadge(entity, color, named));
    if (area.select) {
      cards.push(subheading(areaName(area, t), badges));
      if (buttonStyle) cards.push(areaModesTile(area, t));
      else cards.push(...areaModeButtons(area, hass, t));
    } else if (area.switch) {
      cards.push(subheading(areaName(area, t), badges), {
        type: "tile",
        entity: area.switch,
        name: areaName(area, t),
        tap_action: { action: "toggle" },
        grid_options: { columns: 12 },
      });
    }
  }
  return cards;
}

// The zone's switch, labelled: one of two tiles is shown, a switched-on
// toggle while the zone is included and a switched-off one otherwise
function includedTiles(entity, t) {
  const tile = (icon, condition) => ({
    type: "tile",
    entity,
    name: t.included,
    icon,
    hide_state: true,
    tap_action: { action: "toggle" },
    icon_tap_action: { action: "toggle" },
    visibility: [{ condition: "state", entity, ...condition }],
  });
  return [
    tile("mdi:toggle-switch", { state: "on" }),
    tile("mdi:toggle-switch-off-outline", { state_not: "on" }),
  ];
}

function zonesSection(panel, t, named) {
  const groups = panel.zone_groups || [];
  if (!groups.length) return null;
  const cards = [heading(t.zones, "mdi:motion-sensor")];
  for (const group of groups) {
    const title =
      group.area === null || group.area === undefined
        ? t.otherZones
        : areaName({ number: group.area, label: group.label }, t);
    cards.push(subheading(title));
    for (const zone of group.zones) {
      if (zone.sensor && zone.included) {
        // The zone, and next to it its switch
        cards.push(
          { type: "tile", entity: zone.sensor, ...named },
          ...includedTiles(zone.included, t)
        );
      } else if (zone.sensor) {
        cards.push({ type: "tile", entity: zone.sensor, ...named });
      } else {
        cards.push({
          type: "tile",
          entity: zone.included,
          ...named,
          tap_action: { action: "toggle" },
          icon_tap_action: { action: "toggle" },
        });
      }
    }
  }
  return cards;
}

function outputsSection(panel, t, named) {
  const outputs = panel.outputs || [];
  const thermostats = panel.thermostats || [];
  if (!outputs.length && !thermostats.length) return null;
  return [
    heading(t.outputs, "mdi:toggle-switch-outline"),
    ...outputs.map((output) => ({
      type: "tile",
      entity: output.entity,
      ...named,
      tap_action: { action: "toggle" },
      ...(output.dimmer ? { features: [{ type: "light-brightness" }] } : {}),
    })),
    // Thermostats in the same rows as the outputs
    ...thermostats.map((thermostat) => ({
      type: "tile",
      entity: thermostat.entity,
      ...named,
      state_content: ["state", "current_temperature"],
    })),
  ];
}

function faultsSection(panel, t, named) {
  if (!panel.fault) return null;
  return {
    visibility: whileOn(panel.fault),
    cards: [
      heading(t.faults, "mdi:alert-outline"),
      { type: "tile", entity: panel.fault, ...named },
      ...(panel.faults || []).map((entity) => ({
        type: "tile",
        entity,
        ...named,
        visibility: whileOn(entity),
      })),
    ],
  };
}

function eventsSection(panel, t) {
  if (!panel.event_log) return null;
  return {
    column_span: 2,
    cards: [
      heading(t.events, "mdi:format-list-bulleted-type"),
      {
        type: "markdown",
        content: eventsMarkdown(panel.event_log, t),
        grid_options: { columns: "full" },
      },
    ],
  };
}

function badges(panel, t, named) {
  const result = [];
  for (const entity of [panel.active_scenario, panel.supply_voltage]) {
    if (!entity) continue;
    result.push({ type: "entity", entity, ...named, show_name: true, show_state: true });
  }
  if (panel.fault) {
    result.push({
      type: "entity",
      entity: panel.fault,
      ...named,
      show_name: true,
      show_state: false,
      color: "red",
      visibility: whileOn(panel.fault),
    });
    // While the panel reports no fault. A badge's colour shows only while
    // its entity is on, which the fault sensor is not then: the badge is
    // coloured through a sensor with a value (it reads unknown, and the
    // badge grey, while the panel is not reachable) and opens the fault
    // sensor's details
    const colouredBy = panel.supply_voltage || panel.active_scenario || panel.fault;
    result.push({
      type: "entity",
      entity: colouredBy,
      name: t.noFaults,
      icon: "mdi:check-circle-outline",
      show_name: true,
      show_state: false,
      color: "green",
      tap_action: { action: "more-info", entity: panel.fault },
      visibility: [{ condition: "state", entity: panel.fault, state: "off" }],
    });
  }
  return result;
}

function slug(text) {
  return String(text)
    .normalize("NFKD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

/** The view of one panel; path is its URL path in the dashboard. */
export function panelView(panel, hass, t, path) {
  const named = entityNaming(hass);
  const sections = [
    panelSection(panel, hass, t, named),
    scenariosSection(panel, t),
    areasSection(panel, hass, t, named),
    zonesSection(panel, t, named),
    outputsSection(panel, t, named),
    faultsSection(panel, t, named),
    eventsSection(panel, t),
  ]
    .filter((section) => section)
    .map((section) =>
      Array.isArray(section)
        ? { type: "grid", cards: section }
        : { type: "grid", ...section }
    );
  const view = {
    title: panel.title,
    path,
    type: "sections",
    max_columns: 4,
    sections,
  };
  const viewBadges = badges(panel, t, named);
  if (viewBadges.length) view.badges = viewBadges;
  return view;
}

function messageView(text) {
  return {
    title: TEXTS.en.name,
    path: "panel",
    type: "sections",
    sections: [{ type: "grid", cards: [{ type: "markdown", content: text }] }],
  };
}

/** The dashboard for a reply of the websocket command. */
export function dashboardFromReply(reply, hass, language) {
  const t = texts(language);
  const panels = (reply && reply.panels) || [];
  if (!panels.length) return { views: [messageView(t.noPanels)] };
  const used = new Set();
  const views = panels.map((panel, index) => {
    let path = slug(panel.title) || `panel-${index + 1}`;
    if (used.has(path)) path = `${path}-${index + 1}`;
    used.add(path);
    return panelView(panel, hass, t, path);
  });
  return { views };
}

/** The dashboard configuration: what the strategy's generate() returns. */
export async function generateDashboard(config, hass) {
  const language = hassLanguage(hass);
  const message = { type: WS_TYPE };
  if (config && config.entry_id) message.entry_id = config.entry_id;
  let reply;
  try {
    reply = await hass.callWS(message);
  } catch (_err) {
    return { views: [messageView(texts(language).panelNotFound)] };
  }
  return dashboardFromReply(reply, hass, language);
}

// ---------------------------------------------------------------- elements

function defineElements() {
  class InimSmartLivingDashboardStrategy extends HTMLElement {
    // Generated again when entities or devices change (renamed, enabled)
    static registryDependencies = ["entities", "devices"];

    static async generate(config, hass) {
      return generateDashboard(config, hass);
    }

    static getConfigElement() {
      return document.createElement(EDITOR_TAG);
    }

    static getCreateSuggestions(hass) {
      return {
        title: texts(hassLanguage(hass)).dashboardTitle,
        icon: "mdi:shield-home",
      };
    }
  }

  // The settings: which panel, shown only with several panels
  class InimSmartLivingStrategyEditor extends HTMLElement {
    setConfig(config) {
      this._config = { ...config };
      this._render();
    }

    set hass(hass) {
      const first = !this._hass;
      this._hass = hass;
      if (first) this._loadPanels();
      else if (this._form) this._form.hass = hass;
    }

    async _loadPanels() {
      try {
        this._panels = (await this._hass.callWS({ type: WS_TYPE })).panels || [];
      } catch (_err) {
        this._panels = [];
      }
      this._render();
    }

    _render() {
      if (!this._hass || !this._config || !this._panels) return;
      const t = texts(hassLanguage(this._hass));
      if (this._panels.length < 2) {
        this._form = undefined;
        const note = document.createElement("p");
        note.textContent = t.onePanel;
        this.replaceChildren(note);
        return;
      }
      if (!this._form) {
        this._form = document.createElement("ha-form");
        this._form.computeLabel = () => t.panelPicker;
        this._form.addEventListener("value-changed", (ev) =>
          this._changed(ev.detail.value.entry_id)
        );
        this.replaceChildren(this._form);
      }
      this._form.hass = this._hass;
      this._form.schema = [
        {
          name: "entry_id",
          selector: {
            select: {
              mode: "dropdown",
              options: [
                { value: ALL_PANELS, label: t.allPanels },
                ...this._panels.map((panel) => ({
                  value: panel.entry_id,
                  label: panel.title,
                })),
              ],
            },
          },
        },
      ];
      this._form.data = { entry_id: this._config.entry_id || ALL_PANELS };
    }

    _changed(value) {
      const config = { ...this._config };
      if (!value || value === ALL_PANELS) delete config.entry_id;
      else config.entry_id = value;
      this._config = config;
      this.dispatchEvent(
        new CustomEvent("config-changed", {
          detail: { config },
          bubbles: true,
          composed: true,
        })
      );
    }
  }

  if (!customElements.get(STRATEGY_TAG)) {
    customElements.define(STRATEGY_TAG, InimSmartLivingDashboardStrategy);
  }
  if (!customElements.get(EDITOR_TAG)) {
    customElements.define(EDITOR_TAG, InimSmartLivingStrategyEditor);
  }

  // Listed under Community dashboards in the Add dashboard dialog (Home
  // Assistant 2026.5 and later; earlier versions do not read the list)
  const t = texts(document.documentElement.lang);
  window.customStrategies = window.customStrategies || [];
  if (!window.customStrategies.some((strategy) => strategy.type === STRATEGY)) {
    window.customStrategies.push({
      type: STRATEGY,
      strategyType: "dashboard",
      name: t.name,
      description: t.description,
      documentationURL: DOCUMENTATION,
    });
  }
}

if (typeof window !== "undefined" && typeof customElements !== "undefined") {
  defineElements();
}
