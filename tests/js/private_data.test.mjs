// The configuration page's Private data tab and its Download button, with
// the demo panel's replies (configuration_demo.json, private_data_demo.json:
// made-up values, checked against the integration by its Python tests). The
// page itself runs on a small stand-in for the browser's DOM. Run with
// Node's own test runner: node --test

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { beforeEach, test } from "node:test";

const json = (name) => JSON.parse(readFileSync(new URL(name, import.meta.url), "utf8"));
const CONFIGURATION = json("./configuration_demo.json").panels[0];
const PRIVATE = json("./private_data_demo.json");
// Values that may be on the page, or in a file, only after Show
const SECRETS = ["5678", "908172", "+390000111222", "12345678", "ddns-pass-xyz", "lanpw123"];

// ------------------------------------------- a stand-in for the browser

class FakeElement {
  constructor(tag, source = "") {
    this.tag = tag;
    this.dataset = {};
    this.listeners = {};
    for (const [, name, value] of source.matchAll(/([\w-]+)="([^"]*)"/g)) {
      if (name.startsWith("data-")) this.dataset[name.slice(5)] = value;
    }
    this.classes = (/class="([^"]*)"/.exec(source)?.[1] || "").split(" ");
    this.disabled = /\sdisabled(\s|$)/.test(source);
    this.classList = { toggle() {} };
  }

  addEventListener(type, listener) {
    this.listeners[type] = listener;
  }

  fire(type, event = {}) {
    if (!this.disabled) this.listeners[type]?.({ target: this, stopPropagation() {}, ...event });
  }

  click() {
    if (this.tag === "a") downloads.push({ name: this.download, blob: blobs.get(this.href) });
    this.fire("click");
  }

  appendChild() {}

  remove() {}
}

// The elements of the page's HTML that its selectors ask for
const MATCHES = {
  ".menu": (el) => el.classes.includes("menu"),
  select: (el) => el.tag === "select",
  "nav button": (el) => el.tag === "button" && el.dataset.tab !== undefined,
  ".filters button": (el) => el.tag === "button" && el.dataset.area !== undefined,
  "button[data-entity]": (el) => el.tag === "button" && el.dataset.entity !== undefined,
  "tr.zone": (el) => el.tag === "tr" && el.classes.includes("zone"),
  "[data-now]": (el) => el.dataset.now !== undefined,
  "button.download": (el) => el.classes.includes("download"),
  'button[data-private="show"]': (el) => el.dataset.private === "show",
  'button[data-private="hide"]': (el) => el.dataset.private === "hide",
};

class FakeRoot {
  set innerHTML(html) {
    this.html = html;
    this.elements = [...html.matchAll(/<(button|select|span|tr)\b([^>]*)>/g)].map(
      ([, tag, source]) => new FakeElement(tag, source),
    );
  }

  querySelectorAll(selector) {
    assert.ok(MATCHES[selector], `selector ${selector} not in the stand-in`);
    return this.elements.filter(MATCHES[selector]);
  }

  querySelector(selector) {
    return this.querySelectorAll(selector)[0] || null;
  }

  appendChild() {}
}

const defined = {};
const blobs = new Map();
let downloads = [];
globalThis.HTMLElement = class {
  attachShadow() {
    this.shadowRoot = new FakeRoot();
  }
};
globalThis.customElements = {
  get: (name) => defined[name],
  define: (name, element) => {
    defined[name] = element;
  },
};
globalThis.window = globalThis;
globalThis.document = { createElement: (tag) => new FakeElement(tag) };
URL.createObjectURL = (blob) => {
  const url = `blob:${blobs.size}`;
  blobs.set(url, blob);
  return url;
};
URL.revokeObjectURL = () => {};

// Imported after the stand-in is in place, so that the page is defined
const {
  ELEMENT,
  PRIVATE_WS_TYPE,
  PrivateData,
  WS_TYPE,
  downloadContent,
  downloadFileName,
  privateCards,
  privateErrorText,
  texts,
} = await import(
  "../../custom_components/inim_smartliving_alarm/frontend/inim-smartliving-panel.js"
);

const en = texts("en");
const it = texts("it");

beforeEach(() => {
  downloads = [];
  blobs.clear();
});

const settled = () => new Promise((resolve) => setImmediate(resolve));

/** The page with the demo panel (and a second one), as Home Assistant opens
 * it. Each private data read waits in `reads` until the test answers it. */
async function openPage({ language = "en", panels } = {}) {
  const element = new defined[ELEMENT]();
  const calls = [];
  const reads = [];
  const hass = {
    locale: { language },
    states: {},
    callWS(message) {
      calls.push(message);
      if (message.type === WS_TYPE) {
        return Promise.resolve({
          panels: panels || [
            structuredClone(CONFIGURATION),
            { ...structuredClone(CONFIGURATION), entry_id: "second_entry", title: "Garage" },
          ],
        });
      }
      return new Promise((resolve, reject) => reads.push({ resolve, reject }));
    },
  };
  element.hass = hass;
  await settled();
  const root = element.shadowRoot;
  const page = {
    element,
    hass,
    calls,
    reads,
    html: () => root.html,
    button: (selector) => root.querySelector(selector),
    tab: (name) =>
      root.querySelectorAll("nav button").find((el) => el.dataset.tab === name).click(),
    choosePanel: (entryId) =>
      root.querySelector("select").fire("change", { target: { value: entryId } }),
    show: () => root.querySelector('button[data-private="show"]').click(),
    hide: () => root.querySelector('button[data-private="hide"]').click(),
    async answer(data = PRIVATE) {
      reads.at(-1).resolve(structuredClone(data));
      await settled();
    },
    async download() {
      root.querySelector("button.download").click();
      const { name, blob } = downloads.at(-1);
      const text = await blob.text();
      return { name, text, content: JSON.parse(text) };
    },
  };
  return page;
}

/** The private tab with its values on screen. */
async function openShown(options) {
  const page = await openPage(options);
  page.tab("private");
  page.show();
  await page.answer();
  assertShown(page.html());
  return page;
}

function assertHidden(text) {
  for (const secret of SECRETS) assert.ok(!text.includes(secret), `${secret} is there`);
}

function assertShown(text) {
  for (const secret of SECRETS) assert.ok(text.includes(secret), `${secret} is missing`);
}

// ------------------------------------------------------- what the tab shows

const cardsOf = (data, t = en) =>
  Object.fromEntries(privateCards(data, CONFIGURATION, t).cards.map((card) => [card.key, card]));

test("the cards of the demo panel", () => {
  const view = privateCards(PRIVATE, CONFIGURATION, en);
  assert.equal(view.fallback, false);
  assert.deepEqual(
    view.cards.map((card) => card.title),
    ["User codes", "Installer code", "Phone numbers", "Keys", "Panel and board"],
  );
  const cards = cardsOf(PRIVATE);
  assert.deepEqual(cards.user_codes.columns, ["#", "Name", "PIN"]);
  assert.deepEqual(cards.user_codes.rows, [
    {
      number: 1,
      name: "Master",
      value: "1234",
      chips: [{ text: "Used by Home Assistant", tone: "on" }],
    },
    { number: 2, name: "Family", value: "5678", chips: [] },
  ]);
  assert.equal(cards.user_codes.note, "No PIN: 3-50");
  assert.deepEqual(cards.installer_code.rows, [["Code", "908172"]]);
  assert.deepEqual(cards.phone_numbers.rows, [
    { number: 1, name: "Number 1", value: "+390000111222", chips: [] },
  ]);
  assert.equal(cards.phone_numbers.note, "No number: 2-15");
  assert.deepEqual(cards.keys.rows, [
    { number: 1, name: "Key 1", value: "12345678", chips: [] },
  ]);
  assert.equal(cards.keys.note, "No serial number: 2-100");
  const board = Object.fromEntries(cards.board.rows);
  assert.equal(board["Panel serial number"], "1234567890125678");
  assert.equal(board.Board, "SmartLAN/SI");
  assert.equal(board["MAC address"], "00:08:dc:12:34:56");
  assert.equal(board.Port, "5004");
  assert.equal(board["Dynamic DNS password"], "ddns-pass-xyz");
  assert.equal(board["LAN password on"], "Yes");
  assert.equal(board["LAN password"], "lanpw123");
  assert.equal(cards.board.note, undefined);
});

test("what a panel or a board does not give", () => {
  const cards = cardsOf({
    ...PRIVATE,
    installer_code: null,
    phone_numbers: null,
    keys: null,
    panel_serial: null,
    board: { type: "smartlan_si", fields: null },
  });
  const unavailable = "Not available for this panel's model and firmware";
  assert.deepEqual(cards.installer_code.rows, [["Code", unavailable]]);
  for (const key of ["phone_numbers", "keys"]) {
    assert.deepEqual(cards[key].rows, []);
    assert.equal(cards[key].note, unavailable);
  }
  assert.deepEqual(cards.board.rows, [
    ["Panel serial number", "Not available"],
    ["Board", "SmartLAN/SI"],
  ]);
  assert.match(cards.board.note, /did not answer/);
  assert.equal(privateCards({ ...PRIVATE, fallback: true }, CONFIGURATION, en).fallback, true);
});

test("empty values, and a SmartLAN/G board", () => {
  const fields = Object.fromEntries(Object.keys(PRIVATE.board.fields).map((key) => [key, null]));
  const cards = cardsOf(
    {
      ...PRIVATE,
      installer_code: { entry: 51, pin: null },
      board: {
        type: "smartlan_g",
        fields: { ...fields, port: 5004, board_firmware: "6.12", dynamic_dns_host: "" },
      },
    },
    it,
  );
  assert.deepEqual(cards.installer_code.rows, [["Codice", "Vuoto"]]);
  const board = Object.fromEntries(cards.board.rows);
  assert.equal(board.Scheda, "SmartLAN/G");
  assert.equal(board.Porta, "5004");
  assert.equal(board["Firmware della scheda"], "6.12");
  assert.equal(board["Host del DNS dinamico"], "Vuoto");
  assert.equal(board["Password LAN"], "Non disponibile");
});

test("the errors in the page's language", () => {
  const error = { code: "home_assistant_error", message: "text", translation_key: "private_data_programming" };
  assert.equal(privateErrorText(error, en), en.words.privateError.private_data_programming);
  assert.equal(privateErrorText(error, it), it.words.privateError.private_data_programming);
  assert.equal(
    privateErrorText({ code: "not_found", message: "Panel not found" }, en),
    "The private data could not be read: Panel not found",
  );
});

// ------------------------------------------------------------- the page

test("nothing is asked for or shown until Show", async () => {
  const page = await openPage();
  page.tab("private");
  assert.deepEqual(page.calls, [{ type: WS_TYPE }]);
  assertHidden(page.html());
  assert.equal(page.button('button[data-private="hide"]'), null);

  page.show();
  assert.deepEqual(page.calls[1], { type: PRIVATE_WS_TYPE, entry_id: CONFIGURATION.entry_id });
  assert.match(page.html(), /Reading from the panel/);
  assert.equal(page.button('button[data-private="show"]').disabled, true);
  assertHidden(page.html());

  await page.answer();
  assertShown(page.html());
  assert.equal(page.calls.length, 2);
});

test("the values stay while Home Assistant's states change", async () => {
  const page = await openShown();
  page.element.hass = { ...page.hass, states: { "light.a": { state: "on" } } };
  assertShown(page.html());
  assert.equal(page.calls.length, 2);
});

test("Hide, another tab, another panel and leaving the page clear the values", async () => {
  let page = await openShown();
  page.hide();
  assertHidden(page.html());

  page = await openShown();
  page.tab("overview");
  assertHidden(page.html());
  page.tab("private");
  assertHidden(page.html());

  page = await openShown();
  page.choosePanel("second_entry");
  assertHidden(page.html());
  page.choosePanel(CONFIGURATION.entry_id);
  assertHidden(page.html());

  page = await openShown();
  page.element.disconnectedCallback();
  assertHidden(page.html());
  page.element.hass = { ...page.hass, locale: { language: "it" } };
  assertHidden(page.html());
  assert.equal(page.calls.length, 2);
});

test("a reply that comes after the tab or the panel was left is dropped", async () => {
  for (const leave of [
    (page) => page.tab("zones"),
    (page) => page.choosePanel("second_entry"),
    (page) => page.element.disconnectedCallback(),
  ]) {
    const page = await openPage();
    page.tab("private");
    page.show();
    leave(page);
    await page.answer();
    page.tab("private");
    assertHidden(page.html());
    assertHidden((await page.download()).text);
  }
});

test("a failed read shows its error and no values", async () => {
  const page = await openShown();
  page.show(); // read again: what was shown goes at once
  assertHidden(page.html());
  page.reads.at(-1).reject({ message: "x", translation_key: "private_data_unavailable" });
  await settled();
  assert.ok(page.html().includes(en.words.privateError.private_data_unavailable));
  assertHidden(page.html());
});

test("names and values are escaped", async () => {
  const page = await openPage();
  page.tab("private");
  page.show();
  const data = structuredClone(PRIVATE);
  data.user_codes[0].label = "<img src=x>";
  data.board.fields.lan_password = "<b>&";
  await page.answer(data);
  assert.ok(page.html().includes("&lt;img src=x&gt;"));
  assert.ok(page.html().includes("&lt;b&gt;&amp;"));
  assert.ok(!page.html().includes("<img"));
});

// ------------------------------------------------------------- Download

test("a download holds the private data only while it is shown", async () => {
  const page = await openPage();
  let file = await page.download();
  assert.deepEqual(file.content.configuration, CONFIGURATION);
  assert.ok(!("private_data" in file.content));
  assertHidden(file.text);

  page.tab("private"); // opened, not shown
  assertHidden((await page.download()).text);
  page.show(); // being read
  assertHidden((await page.download()).text);

  await page.answer();
  file = await page.download();
  assert.deepEqual(file.content.private_data, PRIVATE);
  assert.deepEqual(file.content.configuration, CONFIGURATION);

  page.hide();
  assertHidden((await page.download()).text);
  page.show();
  await page.answer();
  page.tab("areas");
  assertHidden((await page.download()).text);
});

test("a download is of the panel chosen", async () => {
  const page = await openPage();
  page.choosePanel("second_entry");
  const file = await page.download();
  assert.equal(file.content.configuration.entry_id, "second_entry");
  assert.match(file.name, /^inim-smartliving-garage-\d{4}-\d{2}-\d{2}\.json$/);
});

test("the file's name and content", () => {
  const day = new Date(2026, 0, 5, 23, 30);
  const name = (title) => downloadFileName({ title }, day);
  assert.equal(name("Home"), "inim-smartliving-home-2026-01-05.json");
  assert.equal(name("Casa al mare / Città"), "inim-smartliving-casa-al-mare-citta-2026-01-05.json");
  assert.equal(name("../.."), "inim-smartliving-panel-2026-01-05.json");
  assert.equal(name(undefined), "inim-smartliving-panel-2026-01-05.json");
  assert.deepEqual(downloadContent({ a: 1 }, null, day), {
    created: day.toISOString(),
    configuration: { a: 1 },
  });
});

test("the values are kept for the panel and the read they belong to", () => {
  const state = new PrivateData();
  const first = state.start("one");
  const second = state.start("one");
  assert.equal(state.finish(first, { old: true }), false);
  assert.equal(state.fail(first, "late"), false);
  assert.equal(state.shown("one"), null);
  assert.equal(state.finish(second, { data: true }), true);
  assert.deepEqual(state.shown("one"), { data: true });
  assert.equal(state.shown("two"), null);
  state.clear();
  assert.equal(state.shown("one"), null);
});
