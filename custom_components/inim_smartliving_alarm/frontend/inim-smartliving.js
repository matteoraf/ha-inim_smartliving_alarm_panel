// Inim SmartLiving dashboard: a Home Assistant dashboard strategy.
//
// Each time the dashboard opens, generate() asks the integration for each
// panel's entities (the inim_smartliving_alarm/dashboard websocket command)
// and lays them out: one sections view per panel, with the alarm cards
// (inim-smartliving-cards.js) for the panel, its areas, zones and events,
// and built-in tiles for outputs and thermostats. It only lays out what the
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
    areas: "Areas",
    zones: "Zones",
    otherZones: "Other zones",
    outputs: "Outputs and climate",
    climate: "Climate",
    area: "Area",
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
    areas: "Aree",
    zones: "Zone",
    otherZones: "Altre zone",
    outputs: "Uscite e clima",
    climate: "Clima",
    area: "Area",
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

// ------------------------------------------------------------------ names
//
// Cards of entities show the entity's own name (translated by Home Assistant,
// or as the user renamed it); these texts name the panel's own items
// (areas) and what has no entity.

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

// ------------------------------------------------------------------ cards

// The alarm cards, shipped with the integration and loaded by it
const CARD = {
  panel: "custom:inim-smartliving-alarm-card",
  area: "custom:inim-smartliving-area-card",
  zones: "custom:inim-smartliving-zones-card",
  events: "custom:inim-smartliving-events-card",
};

function heading(text, icon) {
  return { type: "heading", heading: text, ...(icon ? { icon } : {}) };
}

// ---------------------------------------------------------------- sections

// The panel card, full width: state, scenarios, zones not ready, faults,
// bypassed zones, sirens and calls, Custom scenario
function panelSection(panel) {
  return {
    column_span: 4,
    cards: [
      {
        type: CARD.panel,
        entry_id: panel.entry_id,
        grid_options: { columns: "full" },
      },
    ],
  };
}

// One area card per area: its state, alarm marks and modes
function areasSection(panel, t) {
  const areas = panel.areas || [];
  if (!areas.length) return null;
  return [
    heading(t.areas, "mdi:home-group"),
    ...areas.map((area) => ({
      type: CARD.area,
      entry_id: panel.entry_id,
      area: area.number,
      grid_options: { columns: 12 },
    })),
  ];
}

// One zones card per group of zones, named after its area; two columns of
// the view wide, so that the cards show their zones in two columns
function zonesSection(panel, t) {
  const groups = panel.zone_groups || [];
  if (!groups.length) return null;
  return {
    column_span: 2,
    cards: [
      heading(t.zones, "mdi:motion-sensor"),
      ...groups.map((group) => ({
        type: CARD.zones,
        entry_id: panel.entry_id,
        zones: group.zones.map((zone) => zone.number),
        title:
          group.area === null || group.area === undefined
            ? t.otherZones
            : areaName({ number: group.area, label: group.label }, t),
        // The whole width of the section, both of its columns
        grid_options: { columns: "full" },
      })),
    ],
  };
}

// Headed by what it holds: a restricted user gets no outputs from the
// dashboard command, so their section holds the thermostats only
function outputsSection(panel, t, named) {
  const outputs = panel.outputs || [];
  const thermostats = panel.thermostats || [];
  if (!outputs.length && !thermostats.length) return null;
  return [
    outputs.length
      ? heading(t.outputs, "mdi:toggle-switch-outline")
      : heading(t.climate, "mdi:thermostat"),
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

function eventsSection(panel) {
  if (!panel.event_log) return null;
  return {
    column_span: 4,
    cards: [
      {
        type: CARD.events,
        entry_id: panel.entry_id,
        grid_options: { columns: "full" },
      },
    ],
  };
}

// The supply voltage, with its name, at the top of the view
function badges(panel, named) {
  return panel.supply_voltage
    ? [
        {
          type: "entity",
          entity: panel.supply_voltage,
          ...named,
          show_name: true,
          show_state: true,
        },
      ]
    : [];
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
    panelSection(panel),
    areasSection(panel, t),
    zonesSection(panel, t),
    outputsSection(panel, t, named),
    eventsSection(panel),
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
    // A narrower section after a wider one fills the gap before it (the
    // outputs next to the areas when the zones take a row of their own)
    dense_section_placement: true,
    sections,
  };
  const viewBadges = badges(panel, named);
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
