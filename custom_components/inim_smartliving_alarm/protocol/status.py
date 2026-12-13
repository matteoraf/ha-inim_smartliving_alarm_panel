"""Decoding of the live status registers.

Zones are numbered 0-based over the zone index space of 2L zones: 0..L-1
are the primary zones of the logical terminals, L..2L-1 the second zones of
double terminals. Areas are numbered 1-based.
"""

from dataclasses import dataclass
from enum import IntEnum, StrEnum

from .errors import ProtocolError
from .model import FIXED_OUTPUTS, PanelModel

VOLTS_PER_UNIT = 0.01516  # supply voltage scale in the faults register


class AreaMode(IntEnum):
    """Arming state of an area."""

    NONE = 0  # not valid / not used
    AWAY = 1  # armed total
    STAY = 2  # armed partial
    INSTANT = 3  # armed partial, no entry delay
    DISARMED = 4

    @property
    def armed(self) -> bool:
        """Whether the area is armed in any mode."""
        return self in (AreaMode.AWAY, AreaMode.STAY, AreaMode.INSTANT)


class ZoneState(IntEnum):
    """Real-time state of a zone (2 bits per zone)."""

    SHORT = 0
    STANDBY = 1  # at rest
    ALARM = 2  # open
    TAMPER = 3


@dataclass(frozen=True, slots=True)
class AreaStatus:
    """Area modes and the per-area alarm, tamper and auto-arm masks."""

    modes: dict[int, AreaMode]
    alarm: frozenset[int]
    tamper: frozenset[int]
    alarm_memory: frozenset[int]
    tamper_memory: frozenset[int]
    auto_arm: frozenset[int]

    @property
    def armed(self) -> frozenset[int]:
        """Areas armed in any mode."""
        return frozenset(area for area, mode in self.modes.items() if mode.armed)


@dataclass(frozen=True, slots=True)
class ZoneInclusion:
    """Per zone: included (not bypassed) and in test mode."""

    included: tuple[bool, ...]
    test: tuple[bool, ...]


@dataclass(frozen=True, slots=True)
class ZoneMemory:
    """Alarm memory per zone, tamper memory per terminal and the output image."""

    alarm_memory: tuple[bool, ...]  # per zone (2L)
    terminal_tamper_memory: tuple[bool, ...]  # per logical terminal (L)
    outputs: tuple[bool, ...]  # per logical terminal (L)
    fixed_outputs: tuple[bool, ...]  # O1-O3

    def zone_tamper_memory(self, zone: int) -> bool:
        """The tamper memory of a zone's (0-based) terminal.

        Both zones of a double terminal share it.
        """
        terminals = self.terminal_tamper_memory
        return bool(terminals) and terminals[zone % len(terminals)]


@dataclass(frozen=True, slots=True)
class PanelState:
    """Panel state flags (stato_centrale), a 2-byte word.

    Byte 0 bits 0, 2, 6, 7 and byte 1 bit 0 are never set by firmware 6;
    byte 0 bit 3 (a level sampled at start-up) and byte 1 bit 1 (set only
    during an exchange with a peripheral) have no use here: they are kept
    in raw only.
    """

    installer_enabled: bool  # byte 0 bit 1: the user allows the installer code
    panel_dislodged: bool  # byte 0 bit 4: the panel's wall tamper
    panel_open: bool  # byte 0 bit 5: the panel's cover tamper
    # byte 1 bit 2: the panel restarted after a programming session and the
    # installer software has not acknowledged it yet; stays set until then
    restart_unacknowledged: bool
    no_area_armed: bool  # byte 1 bit 3
    internet_enabled: bool  # byte 1 bit 4: the user's internet option
    service_jumper: bool  # byte 1 bit 5: an input level or a panel option
    programming: bool  # byte 1 bit 6
    voice_board_present: bool  # byte 1 bit 7 is set when absent
    raw: bytes


# (byte, bit) of each flag in the panel state word
_INSTALLER_ENABLED = (0, 1)
_PANEL_DISLODGED = (0, 4)
_PANEL_OPEN = (0, 5)
_RESTART_UNACKNOWLEDGED = (1, 2)
_NO_AREA_ARMED = (1, 3)
_INTERNET_ENABLED = (1, 4)
_SERVICE_JUMPER = (1, 5)
_PROGRAMMING = (1, 6)
_NO_VOICE_BOARD = (1, 7)


class Fault(StrEnum):
    """Faults in bytes 0-1 of the faults register.

    The values are the keys of the panel's own events where one exists.
    """

    ZONE_FUSE_FAULT = "zone_fuse_fault"
    IBUS_FUSE_FAULT = "ibus_fuse_fault"
    BATTERY_FAILURE = "battery_failure"
    MAINS_FAILURE = "mains_failure"
    # Only while the installer has turned telephone-line supervision on
    TELEPHONE_LINE_DOWN = "telephone_line_down"
    RADIO_JAMMING = "radio_jamming"
    # At least one wireless zone has a low battery / is lost
    LOW_BATTERY_WIRELESS_ZONE = "low_battery_wireless_zone"
    WIRELESS_ZONE_LOSS = "wireless_zone_loss"
    GSM_FAULT = "gsm_fault"
    DETECTOR_DUSTY = "detector_dusty"
    ZONE_FAULT = "zone_fault"  # zones in fault memory
    SIREN_FAULT = "siren_fault"  # a siren reports a fault
    # Tamper or loss of the panel or of a peripheral, still going on
    TAMPER_OR_DEVICE_LOSS = "tamper_or_device_loss"
    POWER_SUPPLY_FAULT = "power_supply_fault"
    IP_CONNECTION_LOST = "ip_connection_lost"
    # A keypad reports a problem (which one it reports is not known)
    KEYPAD_FAULT = "keypad_fault"


# (byte, bit) of each fault in the faults register
_FAULT_BITS: dict[Fault, tuple[int, int]] = {
    Fault.ZONE_FUSE_FAULT: (0, 0),
    Fault.IBUS_FUSE_FAULT: (0, 1),
    Fault.BATTERY_FAILURE: (0, 2),
    Fault.MAINS_FAILURE: (0, 3),
    Fault.TELEPHONE_LINE_DOWN: (0, 4),
    Fault.RADIO_JAMMING: (0, 5),
    Fault.LOW_BATTERY_WIRELESS_ZONE: (0, 6),
    Fault.WIRELESS_ZONE_LOSS: (0, 7),
    Fault.GSM_FAULT: (1, 0),
    Fault.DETECTOR_DUSTY: (1, 1),
    Fault.ZONE_FAULT: (1, 2),
    Fault.SIREN_FAULT: (1, 3),
    Fault.TAMPER_OR_DEVICE_LOSS: (1, 4),
    Fault.POWER_SUPPLY_FAULT: (1, 5),
    Fault.IP_CONNECTION_LOST: (1, 6),
    Fault.KEYPAD_FAULT: (1, 7),
}

_VOLTAGE_OFFSET = 2  # bytes 2-3 of the faults register, u16 LE


@dataclass(frozen=True, slots=True)
class Faults:
    """Active faults and the panel supply voltage (volts)."""

    active: frozenset[Fault]
    supply_voltage: float


def decode_area_status(data: bytes, model: PanelModel) -> AreaStatus:
    """Decode the area status register."""
    _check_length(data, model.area_status_length, "area status")
    modes = {}
    for area in range(1, model.areas + 1):
        byte = data[(area - 1) // 2]
        value = byte >> 4 if area % 2 == 0 else byte & 0x0F
        modes[area] = AreaMode(value) if value in AreaMode else AreaMode.NONE
    offset = model.area_mode_bytes

    def mask(index: int) -> frozenset[int]:
        value = int.from_bytes(
            data[offset + 2 * index : offset + 2 * index + 2], "little"
        )
        return frozenset(a for a in range(1, model.areas + 1) if value >> (a - 1) & 1)

    return AreaStatus(modes, mask(0), mask(1), mask(2), mask(3), mask(4))


def decode_zone_states(data: bytes, model: PanelModel) -> tuple[ZoneState, ...]:
    """Decode the zone state register: 2 bits per zone, 4 zones per byte."""
    _check_length(data, model.zone_state_length, "zone state")
    return tuple(
        ZoneState(data[zone // 4] >> (2 * (zone % 4)) & 0b11)
        for zone in range(model.zones)
    )


def decode_zone_inclusion(data: bytes, model: PanelModel) -> ZoneInclusion:
    """Decode the zone inclusion register (inclusion, then test flags)."""
    _check_length(data, model.zone_inclusion_length, "zone inclusion")
    half = model.zone_bitmap_length
    return ZoneInclusion(
        included=_bits(data[:half], model.zones),
        test=_bits(data[half:], model.zones),
    )


def decode_zone_memory(data: bytes, model: PanelModel) -> ZoneMemory:
    """Decode the zone memory register (alarm memory, tamper memory, outputs)."""
    _check_length(data, model.zone_memory_length, "zone memory")
    tamper_start = model.zone_bitmap_length
    outputs_start = tamper_start + model.terminal_bitmap_length
    outputs = _bits(data[outputs_start:], model.terminals + FIXED_OUTPUTS)
    return ZoneMemory(
        alarm_memory=_bits(data[:tamper_start], model.zones),
        terminal_tamper_memory=_bits(data[tamper_start:outputs_start], model.terminals),
        outputs=outputs[: model.terminals],
        fixed_outputs=outputs[model.terminals :],
    )


def decode_active_scenario(data: bytes, model: PanelModel) -> int | None:
    """The active scenario (0-based), or None when no scenario matches."""
    _check_length(data, 1, "active scenario")
    return data[0] if data[0] < model.scenarios else None


def decode_not_ready_zones(data: bytes, model: PanelModel) -> frozenset[int]:
    """Zones that would prevent activating the requested scenario."""
    _check_length(data, model.zone_bitmap_length, "not-ready zones")
    bits = _bits(data, model.zones)
    return frozenset(zone for zone, set_ in enumerate(bits) if set_)


OUTPUT_DETAIL_LENGTH = 8
_OUTPUT_LEVEL_OFFSET = 6
_NO_DETAIL = 0xFF  # the panel's fill when it gives no detail


def decode_output_level(data: bytes) -> int | None:
    """A dimmer output's level (0-100 %) from its output detail reply.

    None when the panel gave no detail (the reply is left filled with 0xFF:
    an output the user code may not drive, or out of range) or the level is
    not a percentage.
    """
    _check_length(data, OUTPUT_DETAIL_LENGTH, "output detail")
    if all(byte == _NO_DETAIL for byte in data):
        return None
    level = data[_OUTPUT_LEVEL_OFFSET] & 0x7F
    return level if level <= 100 else None


def decode_panel_state(data: bytes) -> PanelState:
    """Decode the panel state flags (2 bytes)."""
    _check_length(data, 2, "panel state")

    def flag(position: tuple[int, int]) -> bool:
        byte, bit = position
        return bool(data[byte] >> bit & 1)

    return PanelState(
        installer_enabled=flag(_INSTALLER_ENABLED),
        panel_dislodged=flag(_PANEL_DISLODGED),
        panel_open=flag(_PANEL_OPEN),
        restart_unacknowledged=flag(_RESTART_UNACKNOWLEDGED),
        no_area_armed=flag(_NO_AREA_ARMED),
        internet_enabled=flag(_INTERNET_ENABLED),
        service_jumper=flag(_SERVICE_JUMPER),
        programming=flag(_PROGRAMMING),
        voice_board_present=not flag(_NO_VOICE_BOARD),
        raw=bytes(data),
    )


def decode_faults(data: bytes) -> Faults:
    """Decode the faults register (6 bytes).

    Bytes 0-1 are the faults, bytes 2-3 the supply voltage; bytes 4-5 are
    the panel state flags (decode_panel_state).
    """
    _check_length(data, 6, "faults")
    active = frozenset(
        fault for fault, (byte, bit) in _FAULT_BITS.items() if data[byte] >> bit & 1
    )
    raw_voltage = int.from_bytes(data[_VOLTAGE_OFFSET : _VOLTAGE_OFFSET + 2], "little")
    return Faults(active, round(raw_voltage * VOLTS_PER_UNIT, 2))


def _bits(data: bytes, count: int) -> tuple[bool, ...]:
    """The first count bits, least significant bit of each byte first."""
    return tuple(bool(data[i // 8] >> (i % 8) & 1) for i in range(count))


def _check_length(data: bytes, length: int, what: str) -> None:
    if len(data) != length:
        raise ProtocolError(f"{what}: expected {length} bytes, got {len(data)}")


@dataclass(frozen=True, slots=True)
class CloudStatus:
    """The cloud flag byte in EEPROM: two independent flag bits.

    Either of the two low bits set means the cloud connection is
    configured (both set is the usual state). The other bits have no known
    meaning: they are kept as they are.
    """

    raw: int
    bit_0: bool
    bit_1: bool
    other_bits: int  # bits 2-7, as they are

    @property
    def configured(self) -> bool:
        """Whether the cloud connection is configured."""
        return self.bit_0 or self.bit_1


def decode_cloud_status(data: bytes) -> CloudStatus:
    """Decode the 1-byte cloud flag.

    The copy in the faults register reads 0 while the cloud mode is on, so
    this flag is read from EEPROM.
    """
    _check_length(data, 1, "cloud flag")
    value = data[0]
    return CloudStatus(
        raw=value,
        bit_0=bool(value & 0x01),
        bit_1=bool(value & 0x02),
        other_bits=value & 0xFC,
    )
