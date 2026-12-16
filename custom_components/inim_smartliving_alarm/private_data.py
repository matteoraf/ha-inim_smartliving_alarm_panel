"""The owner's private data, for the admins-only configuration page.

The user codes with their PINs, the installer code, the phone numbers, the
key serials, the panel's serial number and what the board says about
itself (its addresses, dynamic-DNS account and LAN password). Built from
blocks of the panel's report table read on request (PRIVATE_BLOCKS) and the
board's own reply, named with the labels stored in the entry. Nothing of it
is logged or stored: the caller sends it and drops it. No Home Assistant
imports.
"""

from collections.abc import Mapping
from typing import Any

from .api import BlockRead, ReportReads
from .const import BOARD_SMARTLAN_G
from .protocol.commands import decode_pin
from .protocol.masking import decode_production_area
from .protocol.model import LABEL_LENGTH
from .protocol.private_data import (
    KEY_SERIAL_LENGTH,
    PHONE_RECORD_LENGTH,
    decode_key_serials,
    decode_phone_numbers,
)
from .protocol.smartlan import decode_g_reply, decode_si_reply
from .stored_config import name_table

PIN_TABLE = "pin_table"  # the report block of the PIN table
PHONE_NUMBERS = "phone_numbers"
KEY_SERIALS = "key_serials"
PRODUCTION_AREA = "production_area"
CODE_LABELS = "code_labels"  # only its size: how many user codes the table has
# The report blocks the private data is read from
PRIVATE_BLOCKS = (PIN_TABLE, PHONE_NUMBERS, KEY_SERIALS, PRODUCTION_AREA)

# The translation keys of the errors, when the panel is not read
ERROR_UNAVAILABLE = "private_data_unavailable"
ERROR_PROGRAMMING = "private_data_programming"
ERROR_DEBUG_LOG = "private_data_debug_log"
ERRORS = (ERROR_UNAVAILABLE, ERROR_PROGRAMMING, ERROR_DEBUG_LOG)

# The firmware families whose PIN table is known to hold the installer code
# after the user codes
INSTALLER_CODE_FAMILIES = frozenset({"5.1", "6"})

# The board's fields, in the order the page shows them; a field the board
# does not give is None
BOARD_FIELDS = (
    "mac",
    "ip",
    "subnet_mask",
    "gateway",
    "dns",
    "port",
    "board_firmware",
    "dynamic_dns_host",
    "dynamic_dns_user",
    "dynamic_dns_password",
    "lan_password_enabled",
    "lan_password",
)


def _read(reads: ReportReads, name: str) -> BlockRead | None:
    """The block of that name as read, if it was."""
    return next(
        (r for r in reads.reads if r.block.name == name and r.data is not None), None
    )


def installer_code_index(reads: ReportReads) -> int | None:
    """The installer code's index in the PIN table block of the report table.

    None when the panel is read with another model's profile, or with a
    layout whose PIN table is not known to hold it, or when the block does
    not reach that entry.
    """
    if reads.fallback or reads.table.family not in INSTALLER_CODE_FAMILIES:
        return None
    block = reads.table.block(PIN_TABLE)
    index = reads.model.installer_code_index
    if block is None or block.length < (index + 1) * reads.model.pin_length:
        return None
    return index


def installer_code(reads: ReportReads) -> dict[str, Any] | None:
    """The installer code from the PIN table as read.

    Its entry number (1-based) and its digits (None when empty); None when
    it is not known (see installer_code_index) or the table was not read.
    """
    index = installer_code_index(reads)
    read = _read(reads, PIN_TABLE)
    if index is None or read is None or read.data is None:
        return None
    size = reads.model.pin_length
    entry = read.data[index * size : (index + 1) * size]
    if len(entry) < size:
        return None
    return {"entry": index + 1, "pin": decode_pin(entry)}


def _user_code_count(reads: ReportReads, table_length: int) -> int:
    """How many user codes the PIN table holds.

    As many as the table's code labels (its own model's count, also when
    the panel is read with another model's profile), and never more than
    the entries read.
    """
    labels = reads.table.block(CODE_LABELS)
    count = labels.length // LABEL_LENGTH if labels is not None else reads.model.codes
    return min(count, table_length // reads.model.pin_length)


def _label(names: list[str], number: int) -> str:
    return names[number - 1].strip() if 0 < number <= len(names) else ""


def _user_codes(
    reads: ReportReads, stored: Mapping[str, Any]
) -> list[dict[str, Any]] | None:
    read = _read(reads, PIN_TABLE)
    if read is None or read.data is None:
        return None
    names = name_table(stored, "codes")
    size = reads.model.pin_length
    return [
        {
            "number": index + 1,
            "label": _label(names, index + 1),
            "pin": decode_pin(read.data[index * size : (index + 1) * size]),
        }
        for index in range(_user_code_count(reads, len(read.data)))
    ]


def _phone_numbers(
    reads: ReportReads, stored: Mapping[str, Any]
) -> list[dict[str, Any]] | None:
    read = _read(reads, PHONE_NUMBERS)
    if read is None or read.data is None or len(read.data) < PHONE_RECORD_LENGTH:
        return None
    names = name_table(stored, "phone_numbers")
    return [
        {"number": number, "label": _label(names, number), "phone": phone}
        for number, phone in enumerate(decode_phone_numbers(read.data), start=1)
    ]


def _keys(reads: ReportReads, stored: Mapping[str, Any]) -> list[dict[str, Any]] | None:
    read = _read(reads, KEY_SERIALS)
    if read is None or read.data is None or len(read.data) < KEY_SERIAL_LENGTH:
        return None
    names = name_table(stored, "keys")
    return [
        {"number": number, "label": _label(names, number), "serial": serial}
        for number, serial in enumerate(decode_key_serials(read.data), start=1)
    ]


def _panel_serial(reads: ReportReads) -> str | None:
    read = _read(reads, PRODUCTION_AREA)
    if read is None or read.data is None:
        return None
    serial = decode_production_area(read.data).serial.strip()
    return serial or None


def board_fields(board: str, reply: bytes | None) -> dict[str, Any] | None:
    """What the board says about itself, by BOARD_FIELDS; None without a
    reply the board's type decodes."""
    if reply is None:
        return None
    found: dict[str, Any] = dict.fromkeys(BOARD_FIELDS)
    if board == BOARD_SMARTLAN_G:
        g_reply = decode_g_reply(reply)
        if g_reply is None:
            return None
        return found | {"port": g_reply.port, "board_firmware": g_reply.board_firmware}
    si_reply = decode_si_reply(reply)
    if si_reply is None:
        return None
    return found | {
        "mac": si_reply.mac.hex(":"),
        "ip": si_reply.ip or None,
        "subnet_mask": si_reply.subnet_mask or None,
        "gateway": si_reply.gateway or None,
        "dns": si_reply.dns,
        "port": si_reply.port,
        "board_firmware": si_reply.firmware,
        "dynamic_dns_host": si_reply.ddns_host,
        "dynamic_dns_user": si_reply.ddns_user,
        "dynamic_dns_password": si_reply.ddns_password,
        "lan_password_enabled": si_reply.lan_password_enabled,
        "lan_password": si_reply.lan_password,
    }


def private_data(
    reads: ReportReads,
    stored: Mapping[str, Any],
    board: str,
    board_reply: bytes | None,
) -> dict[str, Any]:
    """The private data as the configuration page shows it.

    A list is None when the panel's table has no such block (the panel's
    model and firmware do not tell where it is); an item's value is None
    when it is empty. The installer code is None where it is not known.
    """
    return {
        "fallback": reads.fallback,
        "user_codes": _user_codes(reads, stored),
        "installer_code": installer_code(reads),
        "phone_numbers": _phone_numbers(reads, stored),
        "keys": _keys(reads, stored),
        "panel_serial": _panel_serial(reads),
        "board": {"type": board, "fields": board_fields(board, board_reply)},
    }
