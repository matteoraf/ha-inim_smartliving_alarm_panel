"""The configuration page's private data: its websocket command, the
decoders it uses and the reply file of the JavaScript tests."""

from collections.abc import AsyncGenerator, Callable
import json
import logging
from pathlib import Path
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.inim_smartliving_alarm import websocket_api
from custom_components.inim_smartliving_alarm.api import SmartLivingPanel
from custom_components.inim_smartliving_alarm.const import (
    BOARD_SMARTLAN_G,
    BOARD_SMARTLAN_SI,
    DATA_PANEL,
    DOMAIN,
)
from custom_components.inim_smartliving_alarm.private_data import (
    BOARD_FIELDS,
    ERRORS,
    PRIVATE_BLOCKS,
    board_fields,
    private_data as build_private_data,
)
from custom_components.inim_smartliving_alarm.protocol.model import (
    SMARTLIVING_1050_FW6,
)
from custom_components.inim_smartliving_alarm.protocol.private_data import (
    decode_key_serial,
    decode_key_serials,
    decode_phone_number,
    decode_phone_numbers,
)
from custom_components.inim_smartliving_alarm.protocol.report_blocks import TABLES
from custom_components.inim_smartliving_alarm.transport.smartlan_si import (
    SmartLanSiTransport,
)

from .conftest import add_entry, shows
from .fake_panel import TRANSPORT_G, FakePanel, panel_demo
from .fake_panel.discovery import g_reply
from .fake_panel.state import (
    PanelState,
    panel_505,
    panel_505_fw51,
    panel_515,
    panel_1050,
    panel_1050_fw51,
    panel_10100,
)
from .test_config_flow import OPTIONS, board_form, pick_items, submit, unload_all
from .test_configuration_page import JS_TESTS, all_keys, check_fixture
from .test_system_report import (
    DDNS_PASSWORD,
    DDNS_USER,
    LAN_PASSWORD,
    si_reply_with_credentials,
)

pytestmark = pytest.mark.usefixtures("socket_enabled")

COMMAND = f"{DOMAIN}/private_data"
WEBSOCKET_LOGGER = "homeassistant.components.websocket_api"
# The demo's reply with the values below, for the JavaScript tests
PRIVATE_DEMO = JS_TESTS / "private_data_demo.json"

# Made-up values planted in the fake panels
INSTALLER_PIN = "908172"
PHONE = "+390000111222"
KEY = bytes((12, 34, 56, 78))
KEY_TEXT = "12345678"
SERIAL = "1234567890125678"
OTHER_PINS = ("4321", "5678")  # codes 2 and 3 of the fake panels
SECRETS = (
    *OTHER_PINS,
    INSTALLER_PIN,
    PHONE,
    KEY_TEXT,
    DDNS_USER.decode(),
    DDNS_PASSWORD.decode(),
    LAN_PASSWORD.decode(),
)


def phone_record(number: str) -> bytes:
    """A phone-number record: the number, unused digits, then type and options."""
    return number.encode().ljust(20, b"\xff") + bytes(12)


def plant(state: PanelState, table: tuple[str, str]) -> PanelState:
    """The installer code, a phone number, a key serial and a serial number,
    where the panel's report table has them; the second key reads as one
    with no serial."""
    state.installer_pin = INSTALLER_PIN
    state.serial_number = SERIAL
    blocks = TABLES[table]
    phones = blocks.block("phone_numbers")
    serials = blocks.block("key_serials")
    if phones is not None:
        state.eeprom_extra[phones.address] = phone_record(PHONE)
    if serials is not None:
        state.eeprom_extra[serials.address] = KEY + b"\xff" * 4
    return state


@pytest.fixture
async def fake(socket_enabled: None) -> AsyncGenerator[FakePanel]:
    """A 1050 with the made-up values, its board answering FIND with its
    dynamic-DNS account and LAN password."""
    panel = FakePanel(plant(panel_1050(), ("1050", "6")))
    await panel.start()
    panel.find_reply = si_reply_with_credentials(panel.host, panel.port)
    yield panel
    await panel.stop()


@pytest.fixture
async def entry(hass: HomeAssistant, fake: FakePanel) -> ConfigEntry:
    return await add_entry(hass, fake)


async def private_data(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    entry_id: str,
    token: str | None = None,
) -> dict[str, Any]:
    """The command's reply (the whole message: success, result or error)."""
    client = await (
        hass_ws_client(hass) if token is None else hass_ws_client(hass, token)
    )
    await client.send_json_auto_id({"type": COMMAND, "entry_id": entry_id})
    return await client.receive_json()


async def result(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, entry: ConfigEntry
) -> dict[str, Any]:
    reply = await private_data(hass, hass_ws_client, entry.entry_id)
    assert reply["success"], reply
    return reply["result"]


def by_number(items: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    return {item["number"]: item for item in items}


# ------------------------------------------------------------------- values


@pytest.mark.parametrize(
    ("state", "table", "codes", "keys", "installer", "serial"),
    [
        (panel_1050, ("1050", "6"), 50, 100, 51, SERIAL),
        (panel_10100, ("10100", "6"), 100, 150, 101, SERIAL),
        (panel_505, ("505", "6"), 30, 50, 31, SERIAL),
        (panel_515, ("515", "6"), 30, 50, 31, SERIAL),
        (panel_1050_fw51, ("1050", "5.1"), 50, 100, 51, None),
        (panel_505_fw51, ("505", "5.1"), 30, 50, 31, None),
    ],
)
@pytest.mark.real_http
async def test_values_of_each_model(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    state: Callable[[], PanelState],
    table: tuple[str, str],
    codes: int,
    keys: int,
    installer: int,
    serial: str | None,
) -> None:
    """The user codes, the installer code, the phone numbers and the key
    serials as each model's table places them, named with the stored
    labels; the panel's serial number where the table reads it; the board's
    own fields."""
    fake = FakePanel(plant(state(), table))
    await fake.start()
    fake.find_reply = si_reply_with_credentials(fake.host, fake.port)
    try:
        entry = await add_entry(hass, fake)
        data = await result(hass, hass_ws_client, entry)
    finally:
        await unload_all(hass)
        await fake.stop()
    assert data["entry_id"] == entry.entry_id
    assert data["fallback"] is False
    user_codes = data["user_codes"]
    assert [item["number"] for item in user_codes] == list(range(1, codes + 1))
    assert [item["pin"] for item in user_codes[:4]] == ["1234", "4321", "5678", None]
    assert all(item["pin"] is None for item in user_codes[3:])
    assert all(isinstance(item["label"], str) for item in user_codes)
    assert data["installer_code"] == {"entry": installer, "pin": INSTALLER_PIN}
    phones = data["phone_numbers"]
    assert len(phones) == 15
    assert phones[0]["phone"] == PHONE
    assert all(item["phone"] is None for item in phones[1:])
    key_items = data["keys"]
    assert len(key_items) == keys
    assert key_items[0]["serial"] == KEY_TEXT
    assert all(item["serial"] is None for item in key_items[1:])
    assert data["panel_serial"] == serial
    fields = data["board"]["fields"]
    assert data["board"]["type"] == BOARD_SMARTLAN_SI
    assert list(fields) == list(BOARD_FIELDS)
    assert fields["mac"] == "00:08:dc:12:34:56"
    assert fields["ip"] == "127.0.0.1"
    assert fields["dynamic_dns_host"] == "home.ddns.test"
    assert fields["dynamic_dns_user"] == DDNS_USER.decode()
    assert fields["dynamic_dns_password"] == DDNS_PASSWORD.decode()
    assert fields["lan_password_enabled"] is True
    assert fields["lan_password"] == LAN_PASSWORD.decode()


@pytest.mark.real_http
async def test_labels_name_the_items(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, socket_enabled: None
) -> None:
    """The demo panel's code and key names, as stored at the last read."""
    fake = FakePanel(plant(panel_demo(), ("1050", "6")))
    await fake.start()
    try:
        entry = await add_entry(hass, fake)
        data = await result(hass, hass_ws_client, entry)
    finally:
        await unload_all(hass)
        await fake.stop()
    codes = by_number(data["user_codes"])
    assert codes[1] == {"number": 1, "label": "Master", "pin": "1234"}
    assert codes[2] == {"number": 2, "label": "Family", "pin": "5678"}
    assert by_number(data["keys"])[1] == {
        "number": 1,
        "label": "Key 1",
        "serial": KEY_TEXT,
    }
    assert by_number(data["phone_numbers"])[1] == {
        "number": 1,
        "label": "",
        "phone": PHONE,
    }


@pytest.mark.real_http
async def test_installer_code_empty(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    fake: FakePanel,
    entry: ConfigEntry,
) -> None:
    fake.state.installer_pin = None
    data = await result(hass, hass_ws_client, entry)
    assert data["installer_code"] == {"entry": 51, "pin": None}


@pytest.mark.parametrize(
    ("state", "firmware"),
    [(panel_1050, "5.07 01050  "), (panel_10100, "5.07 10100  ")],
)
async def test_another_models_layout(
    state: Callable[[], PanelState], firmware: str
) -> None:
    """A panel read with another model's profile (firmware 5.0): no
    installer code, and no phone numbers or key serials, which its table
    does not place; the reply says the values may be wrong."""
    panel_state = state()
    panel_state.firmware = firmware
    panel_state.installer_pin = INSTALLER_PIN
    fake = FakePanel(panel_state)
    await fake.start()
    panel = SmartLivingPanel(
        SmartLanSiTransport(fake.host, fake.port, reconnect_pause=0.01),
        "1234",
        fallback_model=SMARTLIVING_1050_FW6,
    )
    try:
        reads = await panel.read_report_blocks(PRIVATE_BLOCKS)
    finally:
        await panel.close()
        await fake.stop()
    data = build_private_data(reads, {}, BOARD_SMARTLAN_SI, None)
    assert data["fallback"] is True
    assert data["installer_code"] is None
    assert data["phone_numbers"] is None
    assert data["keys"] is None
    assert data["panel_serial"] is None
    assert isinstance(data["user_codes"], list)


@pytest.mark.real_http
async def test_smartlan_g_board(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    monkeypatch: pytest.MonkeyPatch,
    socket_enabled: None,
) -> None:
    """A SmartLAN/G board gives its firmware and port only; the board's user
    name and password, which the entry holds, are not in the reply."""
    username, password = "g-user-7314", "g-pass-5521"
    fake = FakePanel(transport=TRANSPORT_G, username=username, password=password)
    await fake.start()
    port = fake.port

    async def reply(host: str, board: str, *args: Any, **kwargs: Any) -> bytes:
        assert board == BOARD_SMARTLAN_G
        return g_reply(fake, "Panel G")

    monkeypatch.setattr(websocket_api, "async_board_reply", reply)
    try:
        flow_id = await board_form(hass, "smartlan_g")
        found = await submit(
            hass,
            flow_id,
            {
                "host": fake.host,
                "port": fake.port,
                "username": username,
                "password": password,
                "pin": "1234",
                "panel_name": "Panel G",
            },
        )
        await pick_items(hass, flow_id, found)
        entry = (await submit(hass, flow_id, OPTIONS))["result"]
        data = await result(hass, hass_ws_client, entry)
    finally:
        await unload_all(hass)
        await fake.stop()
    assert data["board"]["type"] == BOARD_SMARTLAN_G
    fields = data["board"]["fields"]
    assert fields["port"] == port
    assert fields["board_firmware"] == "6.12"
    assert {key for key, value in fields.items() if value is not None} == {
        "port",
        "board_firmware",
    }
    text = json.dumps(data)
    assert username not in text
    assert password not in text


@pytest.mark.real_http
async def test_board_not_answering(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    monkeypatch: pytest.MonkeyPatch,
    fake: FakePanel,
    entry: ConfigEntry,
) -> None:
    """A board in use answers neither over TCP nor by broadcast: the panel's
    values are still given, the board's fields are not."""
    fake.answer_find = False
    searched = []

    async def reply(host: str, board: str, *args: Any, **kwargs: Any) -> None:
        searched.append((host, board))

    monkeypatch.setattr(websocket_api, "async_board_reply", reply)
    data = await result(hass, hass_ws_client, entry)
    assert searched == [(fake.host, BOARD_SMARTLAN_SI)]
    assert data["board"] == {"type": BOARD_SMARTLAN_SI, "fields": None}
    assert data["user_codes"][0]["pin"] == "1234"


# ---------------------------------------------------------------- who, what


@pytest.mark.real_http
async def test_admins_only(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_access_token: str,
    fake: FakePanel,
    entry: ConfigEntry,
) -> None:
    """A user who is not an admin is refused, and nothing is read."""
    requests, finds = len(fake.requests), fake.find_requests
    reply = await private_data(
        hass, hass_ws_client, entry.entry_id, token=hass_read_only_access_token
    )
    assert not reply["success"]
    assert reply["error"]["code"] == "unauthorized"
    assert (len(fake.requests), fake.find_requests) == (requests, finds)


@pytest.mark.real_http
async def test_unknown_or_unloaded_panel(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, entry: ConfigEntry
) -> None:
    reply = await private_data(hass, hass_ws_client, "not_a_panel")
    assert reply["error"]["code"] == "not_found"
    assert await hass.config_entries.async_unload(entry.entry_id)
    reply = await private_data(hass, hass_ws_client, entry.entry_id)
    assert reply["error"]["code"] == "not_found"


@pytest.mark.real_http
async def test_nothing_logged(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    caplog: pytest.LogCaptureFixture,
    entry: ConfigEntry,
) -> None:
    """No PIN, phone number, key serial or board password in the log, even
    at debug level."""
    caplog.set_level(logging.DEBUG)
    caplog.set_level(logging.INFO, logger=WEBSOCKET_LOGGER)
    data = await result(hass, hass_ws_client, entry)
    assert data["user_codes"][1]["pin"] == OTHER_PINS[0]
    for secret in (*SECRETS, "1234"):
        assert not shows(secret, caplog.text), secret


@pytest.mark.real_http
async def test_refused_while_messages_are_logged(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    caplog: pytest.LogCaptureFixture,
    fake: FakePanel,
    entry: ConfigEntry,
) -> None:
    """With Home Assistant's websocket messages in the log (debug level),
    the panel is not read and the log holds none of the values; once they
    are no longer logged, the same connection gets the values."""
    caplog.set_level(logging.DEBUG, logger=WEBSOCKET_LOGGER)
    client = await hass_ws_client(hass)
    requests, finds = len(fake.requests), fake.find_requests
    command = {"type": COMMAND, "entry_id": entry.entry_id}
    await client.send_json_auto_id(command)
    reply = await client.receive_json()
    assert not reply["success"]
    assert reply["error"]["translation_key"] == "private_data_debug_log"
    assert (len(fake.requests), fake.find_requests) == (requests, finds)
    caplog.set_level(logging.INFO, logger=WEBSOCKET_LOGGER)
    await client.send_json_auto_id(command)
    assert (await client.receive_json())["success"]
    assert "Sending b'" in caplog.text  # the log was on
    for secret in SECRETS:
        assert not shows(secret, caplog.text), secret


@pytest.mark.real_http
async def test_nothing_kept(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, entry: ConfigEntry
) -> None:
    """After the reply, nothing of it is in the entry, Home Assistant's data
    or the connection's trace."""

    def own_keys() -> set[str]:
        return {str(key) for key in hass.data if str(key).startswith(DOMAIN)}

    keys = own_keys()
    await result(hass, hass_ws_client, entry)
    assert own_keys() == keys
    panel = hass.data[DOMAIN][entry.entry_id][DATA_PANEL]
    kept = [
        json.dumps(dict(entry.data), default=str),
        json.dumps(dict(entry.options), default=str),
        repr(hass.data[DOMAIN]),
        repr(vars(panel)),
        repr(vars(panel.transport)),
        json.dumps(list(panel.transport.stats.trace), default=str),
    ]
    for text in kept:
        for secret in SECRETS:
            assert not shows(secret, text), secret


# ------------------------------------------------------------------- errors


@pytest.mark.real_http
async def test_programming_mode(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    fake: FakePanel,
    entry: ConfigEntry,
) -> None:
    """A panel in programming mode: an error with its message, nothing read."""
    fake.state.in_programming = True
    reply = await private_data(hass, hass_ws_client, entry.entry_id)
    assert not reply["success"]
    error = reply["error"]
    assert error["translation_key"] == "private_data_programming"
    assert error["message"] == (
        "The panel is in programming mode, so its private data was not read. "
        "Try again when programming has ended"
    )
    for secret in SECRETS:
        assert not shows(secret, json.dumps(reply)), secret


@pytest.mark.real_http
async def test_panel_not_answering(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    caplog: pytest.LogCaptureFixture,
    fake: FakePanel,
    entry: ConfigEntry,
) -> None:
    """The PIN table cannot be read: an error with its message and no data;
    nothing of the rest is sent."""
    pins = TABLES[("1050", "6")].block("pin_table")
    assert pins is not None
    fake.unreadable_eeprom = [range(pins.address, pins.address + pins.length)]
    caplog.set_level(logging.DEBUG)
    caplog.set_level(logging.INFO, logger=WEBSOCKET_LOGGER)
    reply = await private_data(hass, hass_ws_client, entry.entry_id)
    assert not reply["success"]
    error = reply["error"]
    assert error["translation_key"] == "private_data_unavailable"
    assert error["message"] == (
        "The panel did not answer, so its private data was not read. Try again later"
    )
    for text in (json.dumps(reply), caplog.text):
        for secret in SECRETS:
            assert not shows(secret, text), secret


@pytest.mark.real_http
async def test_panel_unreachable(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    fake: FakePanel,
    entry: ConfigEntry,
) -> None:
    fake.refuse_connections = True
    fake.drop_client()
    reply = await private_data(hass, hass_ws_client, entry.entry_id)
    assert not reply["success"]
    assert reply["error"]["translation_key"] == "private_data_unavailable"


# ----------------------------------------------------------------- decoders


@pytest.mark.parametrize(
    ("record", "number"),
    [
        (phone_record("+390123456789"), "+390123456789"),
        (b"0123\x00456".ljust(32, b"\xff"), "0123456"),
        (b"12345678901234567890" + b"99" + bytes(10), "12345678901234567890"),
        (b"\xff" * 32, None),
        (bytes(32), None),
        (b"  \xff" + bytes(29), None),
    ],
)
def test_decode_phone_number(record: bytes, number: str | None) -> None:
    assert decode_phone_number(record) == number


def test_decode_phone_numbers() -> None:
    data = phone_record("112") + b"\xff" * 32 + phone_record("0039") + b"\x31" * 5
    assert decode_phone_numbers(data) == ["112", None, "0039"]


@pytest.mark.parametrize(
    ("entry", "serial"),
    [
        (bytes((12, 34, 56, 78)), "12345678"),
        (bytes((0, 0, 0, 1)), "0001"),
        (bytes((255, 0, 0, 0)), "255000"),
        (bytes(4), None),
        (b"\xff" * 4, None),
        (b"\x01\x02", None),
    ],
)
def test_decode_key_serial(entry: bytes, serial: str | None) -> None:
    assert decode_key_serial(entry) == serial


def test_decode_key_serials() -> None:
    assert decode_key_serials(KEY + bytes(4) + b"\x01") == [KEY_TEXT, None]


def test_board_fields_without_a_reply() -> None:
    assert board_fields(BOARD_SMARTLAN_SI, None) is None
    assert board_fields(BOARD_SMARTLAN_SI, b"not a reply") is None
    assert board_fields(BOARD_SMARTLAN_G, b"err") is None


# ------------------------------------------------ fixture for the page


def test_errors_have_texts() -> None:
    """Each error has a text of its own in Home Assistant; the JavaScript
    tests check the page's."""
    assert all_keys()["privateError"] == list(ERRORS)
    strings = json.loads(
        (
            Path(__file__).parents[1]
            / "custom_components"
            / "inim_smartliving_alarm"
            / "strings.json"
        ).read_text()
    )
    assert set(ERRORS) <= set(strings["exceptions"])


@pytest.mark.real_http
async def test_demo_reply_file_is_current(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, socket_enabled: None
) -> None:
    """The JavaScript tests use the demo panel's reply, with the values
    above planted, as it is."""
    fake = FakePanel(plant(panel_demo(), ("1050", "6")))
    await fake.start()
    fake.find_reply = si_reply_with_credentials(fake.host, fake.port)
    try:
        entry = await add_entry(hass, fake, name="Home")
        data = await result(hass, hass_ws_client, entry)
    finally:
        await unload_all(hass)
        await fake.stop()
    # Values that change from run to run
    data |= {"entry_id": "demo_entry"}
    data["board"]["fields"] |= {"ip": "192.168.1.90", "port": 5004}
    assert list(data["board"]["fields"]) == all_keys()["boardField"]
    check_fixture(PRIVATE_DEMO, data)
