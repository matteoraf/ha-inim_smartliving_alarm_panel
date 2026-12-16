"""The owner's private programming: phone numbers and key serials.

Both tables are read whole (see the report tables) and decoded here; the PIN
table is decoded with decode_pin. They are secret: never logged or stored.

Phone numbers: one 32-byte record per number. The number is in the first 20
bytes, as ASCII characters, up to the first unused byte (0xFF); zero bytes
are skipped. The bytes after it (the number's type and options) are not
decoded.

Key serials: 4 bytes per key, shown as the installer software shows them:
each byte's decimal value, one after the other. A key with every byte 0x00
or every byte 0xFF has no serial.
"""

PHONE_RECORD_LENGTH = 32
PHONE_DIGITS = 20
PHONE_UNUSED = 0xFF
KEY_SERIAL_LENGTH = 4
_NO_SERIAL = (bytes(KEY_SERIAL_LENGTH), b"\xff" * KEY_SERIAL_LENGTH)


def decode_phone_number(record: bytes) -> str | None:
    """A phone-number record as its number; None when empty."""
    characters = []
    for byte in record[:PHONE_DIGITS]:
        if byte == PHONE_UNUSED:
            break
        if byte:
            characters.append(byte)
    text = bytes(characters).decode("ascii", "replace").strip()
    return text or None


def decode_phone_numbers(data: bytes) -> list[str | None]:
    """Every whole record of a phone-number table, in order."""
    return [
        decode_phone_number(data[start : start + PHONE_RECORD_LENGTH])
        for start in range(0, len(data) - PHONE_RECORD_LENGTH + 1, PHONE_RECORD_LENGTH)
    ]


def decode_key_serial(entry: bytes) -> str | None:
    """A key's serial as text; None when the key has none."""
    if len(entry) < KEY_SERIAL_LENGTH or entry[:KEY_SERIAL_LENGTH] in _NO_SERIAL:
        return None
    return "".join(str(byte) for byte in entry[:KEY_SERIAL_LENGTH])


def decode_key_serials(data: bytes) -> list[str | None]:
    """Every whole entry of a key-serial table, in order."""
    return [
        decode_key_serial(data[start : start + KEY_SERIAL_LENGTH])
        for start in range(0, len(data) - KEY_SERIAL_LENGTH + 1, KEY_SERIAL_LENGTH)
    ]
