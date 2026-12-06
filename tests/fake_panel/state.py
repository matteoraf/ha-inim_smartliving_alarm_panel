"""State of the fake SmartLiving panel and how it is encoded on the wire."""

from __future__ import annotations

from dataclasses import dataclass, field, replace

from . import captures, const as c


def checksum(data: bytes) -> int:
    """Sum of all bytes, modulo 256."""
    return sum(data) & 0xFF


def encode_pin(pin: str | None) -> bytes:
    """Encode a PIN as six bytes, one digit per byte, padded with 0xFF."""
    if pin is None:
        return b"\xff" * c.PIN_LENGTH
    digits = bytes(int(digit) for digit in pin)
    return digits + b"\xff" * (c.PIN_LENGTH - len(digits))


def _label(text: str) -> bytes:
    encoded = b"".join(
        bytes((c.LABEL_CHARACTERS[char],))
        if char in c.LABEL_CHARACTERS
        else char.encode("ascii")
        for char in text
    )
    return encoded[: c.LABEL_LENGTH].ljust(c.LABEL_LENGTH, b" ")


def _bitmap(bits: list[bool], length: int, pad: bool = False) -> bytes:
    out = bytearray(b"\xff" * length if pad else bytes(length))
    for index in range(length * 8):
        value = bits[index] if index < len(bits) else pad
        if value:
            out[index // 8] |= 1 << (index % 8)
        else:
            out[index // 8] &= ~(1 << (index % 8)) & 0xFF
    return bytes(out)


def _mask_bits(mask: int, count: int) -> list[int]:
    """1-based numbers of the set bits of a mask."""
    return [bit + 1 for bit in range(count) if mask >> bit & 1]


@dataclass
class EventRecord:
    """One entry of the event log."""

    timestamp: int  # seconds since 2000-01-01, panel local time
    areas: int  # area bitmask
    agent: int
    location: int
    code: int  # event code, bit 7 set for an activation
    text: str = ""
    agent_text: str = ""
    location_text: str = ""

    def to_bytes(self) -> bytes:
        """The 9-byte record stored in EEPROM."""
        return (
            self.timestamp.to_bytes(4, "little")
            + self.areas.to_bytes(2, "little")
            + bytes((self.agent, self.location, self.code))
        )

    @classmethod
    def from_bytes(cls, data: bytes, text: str = "") -> EventRecord:
        """Parse a 9-byte record."""
        return cls(
            timestamp=int.from_bytes(data[0:4], "little"),
            areas=int.from_bytes(data[4:6], "little"),
            agent=data[6],
            location=data[7],
            code=data[8],
            text=text,
        )


# An area without delays: pre-arm warning 3 min, patrol 5 min, reset the alarm
# memory on arming and clear the call queue on disarm (as on a real 1050)
AREA_RECORD = bytes((0x00, 0x00, 0x00, 0x03, 0x00, 0x05, 0xA0))


@dataclass
class PanelState:
    """Configuration and live state of a fake SmartLiving panel (1050 by default).

    Lists sized by the model are created for the layout given, e.g.
    PanelState(layout=c.LAYOUT_10100).
    """

    layout: c.Layout = c.LAYOUT_1050
    firmware: str = ""  # default: "6.07 " + the layout's model field
    brand: int = 0
    hardware_signature: bytes = b"\xb2\x55"
    serial_number: str = "0000000000000001"  # made up; real ones are 16 digits

    # Configuration
    pins: list[str | None] = field(default_factory=lambda: [None] * c.NUM_CODES)
    # The installer code: the PIN-table entry after the user codes
    installer_pin: str | None = None
    code_records: list[bytes] = field(
        default_factory=lambda: [bytes(c.CODE_RECORD_LENGTH)] * c.NUM_CODES
    )
    terminal_types: list[int] = field(
        default_factory=lambda: [c.TERMINAL_NULL] * c.NUM_TERMINALS
    )
    physical_map: list[int] = field(
        default_factory=lambda: [0xFF] * c.NUM_PHYSICAL_SLOTS
    )
    zone_areas: list[int] = field(default_factory=lambda: [0] * c.NUM_ZONES)
    # Zone record options (byte 3) and options 2 (byte 4), by 0-based zone
    zone_options: dict[int, tuple[int, int]] = field(default_factory=dict)
    # Whole zone (9-byte) and terminal (12-byte) records, by 0-based index,
    # in place of the ones built from the fields above
    zone_records: dict[int, bytes] = field(default_factory=dict)
    terminal_records: dict[int, bytes] = field(default_factory=dict)
    # Area records (7 bytes) by 0-based area; the others read as AREA_RECORD
    area_records: dict[int, bytes] = field(default_factory=dict)
    scenario_records: list[bytes] = field(
        default_factory=lambda: [bytes(c.SCENARIO_RECORD_LENGTH)] * c.NUM_SCENARIOS
    )
    labels: dict[int, list[str]] = field(default_factory=dict)
    # Bytes written over the built EEPROM image, by address (tests plant
    # phone numbers, key serials or a canary pattern with it)
    eeprom_extra: dict[int, bytes] = field(default_factory=dict)
    # Enabled devices: kind ("keypads", "readers", ...) -> 0-based numbers
    peripherals: dict[str, list[int]] = field(default_factory=dict)

    # Live state
    area_modes: list[int] = field(
        default_factory=lambda: [c.MODE_DISARMED] * c.NUM_AREAS
    )
    area_alarm: int = 0
    area_tamper: int = 0
    area_alarm_memory: int = 0
    area_tamper_memory: int = 0
    area_auto_arm: int = 0xFFFF
    zone_states: list[int] = field(default_factory=lambda: [c.ZONE_REST] * c.NUM_ZONES)
    zone_included: list[bool] = field(default_factory=lambda: [True] * c.NUM_ZONES)
    zone_memory: list[bool] = field(default_factory=lambda: [False] * c.NUM_ZONES)
    outputs: dict[int, int] = field(default_factory=dict)  # logical terminal -> value
    fixed_outputs: list[bool] = field(default_factory=lambda: [False] * 3)
    # Output programming: O1-O3 records (monostable time, options; 2 bytes
    # each) and, by 0-based terminal, bytes 9-10 of a terminal record
    fixed_output_records: bytes = bytes(6)
    output_programming: dict[int, tuple[int, int]] = field(default_factory=dict)
    # The panel refuses output commands as if their areas were armed
    outputs_locked: bool = False
    # Outputs marked as home automation: terminal (0-based), or L + 0-2 for O1-O3
    home_automation: set[int] = field(default_factory=set)
    active_scenario: int | None = None
    # Fault flags and supply voltage (13.8 V): bytes 0-3 of the faults register,
    # which ends with the panel state flags
    faults: bytes = bytes((0, 0)) + (910).to_bytes(2, "little")
    # Keypad room temperatures by 0-based keypad. A keypad not listed has
    # no sensor: it answers with keypad_temperature_raw (an implausible
    # value by default), or not at all when in silent_keypads
    keypad_temperatures: dict[int, float] = field(default_factory=dict)
    keypad_temperature_raw: dict[int, int] = field(default_factory=dict)
    silent_keypads: set[int] = field(default_factory=set)
    # Thermostat blocks (195 bytes, or the first bytes of one) by 0-based
    # keypad; the others read as a 1050 6.07 left them from the factory:
    # off, winter, 20.0 degrees as the manual setpoint and every program hour
    thermostat_blocks: dict[int, bytes] = field(default_factory=dict)
    # Keypads whose thermostat is calling now ("Thermostat ON")
    thermostats_on: set[int] = field(default_factory=set)
    command_result: int = c.RESULT_OK
    # Arming an area (directly or by scenario) with a zone not at rest is
    # accepted, as a real 1050 does; True refuses it with the "open zones"
    # result, as a panel programmed not to allow arming with zones not ready
    block_arming_when_not_ready: bool = False
    # Zones (0-based) reported as not ready although at rest, as a real panel
    # reports delayed zones
    extra_not_ready: set[int] = field(default_factory=set)
    # Zones (0-based) reported as ready whatever their state: the panel's
    # list, not the zone states, decides
    forced_ready: set[int] = field(default_factory=set)
    # Programming mode: shown in the panel state flags; commands are ignored
    # and the result register keeps the previous result, as on a real panel
    in_programming: bool = False
    # Enter programming mode when the next command arrives (before it is run)
    enter_programming_on_command: bool = False
    voice_board: bool = True
    # Panel state flags read on a 1050 with firmware 6.07 at rest: the
    # installer enabled, a restart after programming not acknowledged and
    # the internet option on (encoded 0a 1c with no area armed)
    installer_enabled: bool = True
    restart_unacknowledged: bool = True
    internet_enabled: bool = True
    # The panel's own tamper: cover open, panel off the wall
    panel_open: bool = False
    panel_dislodged: bool = False
    calls_cleared: int = 0  # 0x200B with 1

    # Bytes seen on the hardware whose meaning is unknown
    zone_state_tail: int = 0x4E
    zone_inclusion_tail: bytes = bytes(12) + b"\x40"
    zone_memory_middle: bytes = bytes(c.NUM_TERMINALS // 8 + 1)

    # Event log ring
    events: list[EventRecord | None] = field(
        default_factory=lambda: [None] * c.EVENT_RING_SIZE
    )
    event_head: int = 0
    event_tail: int = 0
    clock: int = 847787415  # seconds since 2000-01-01 (2026-11-12 08:30:15)

    def __post_init__(self) -> None:
        """Size the model-dependent lists for the layout."""
        lay = self.layout
        if not self.firmware:
            self.firmware = f"6.07 {lay.model}  "
        sized = {
            "pins": (lay.codes, None),
            "code_records": (lay.codes, bytes(lay.code_record_length)),
            "terminal_types": (lay.terminals, c.TERMINAL_NULL),
            "physical_map": (lay.physical_slots, 0xFF),
            "zone_areas": (lay.zones, 0),
            "scenario_records": (c.NUM_SCENARIOS, bytes(lay.scenario_record_length)),
            "area_modes": (lay.areas, c.MODE_DISARMED),
            "zone_states": (lay.zones, c.ZONE_REST),
            "zone_included": (lay.zones, True),
            "zone_memory": (lay.zones, False),
            "events": (lay.event_ring_size, None),
        }
        for name, (count, fill) in sized.items():
            if len(getattr(self, name)) != count:
                setattr(self, name, [fill] * count)
        if len(self.zone_memory_middle) != lay.terminal_bitmap_length:
            self.zone_memory_middle = bytes(lay.terminal_bitmap_length)
        if len(self.zone_inclusion_tail) != lay.zone_bitmap_length:
            self.zone_inclusion_tail = bytes(lay.zone_bitmap_length)

    # ------------------------------------------------------------------ memory

    def ram_read(self, address: int, length: int) -> bytes:
        """Read RAM (registers with special framing are handled by the server).

        The status registers are built on request and answer at their own
        address only. All other RAM is flat, as on the real panel: a read may
        start anywhere, e.g. inside the model string, and unknown bytes are 0.
        """
        dynamic = {
            c.RAM_AREA_STATUS: self.encode_area_status,
            c.RAM_ZONE_STATE: self.encode_zone_state,
            c.RAM_ZONE_INCLUSION: self.encode_zone_inclusion,
            c.RAM_ZONE_MEMORY: self.encode_zone_memory,
            c.RAM_COMMAND_RESULT: lambda: bytes((self.command_result,)),
            c.RAM_FAULTS: lambda: self.faults + self.encode_panel_state(),
            c.RAM_KEYPAD_STATUS: self.encode_keypad_status,
        }
        if address in dynamic:
            return dynamic[address]()[:length].ljust(length, b"\x00")
        memory: dict[int, int] = {}
        for start, data in self._static_ram().items():
            for offset, byte in enumerate(data):
                memory[start + offset] = byte
        return bytes(memory.get(a, 0) for a in range(address, address + length))

    def _static_ram(self) -> dict[int, bytes]:
        """Blocks of plain RAM by start address."""
        ram = {
            c.RAM_FIRMWARE: self.firmware.encode("ascii"),
            c.RAM_SERIAL_NUMBER: self.serial_number.encode("ascii"),
            c.RAM_HW_SIGNATURE: self.hardware_signature,
            c.RAM_BRAND: self.brand.to_bytes(2, "little"),
            c.RAM_PANEL_STATE: self.encode_panel_state(),
        }
        for register, (offset, _count) in self.layout.labels.items():
            ram[register] = offset.to_bytes(2, "little")
        return ram

    def encode_panel_state(self) -> bytes:
        """Panel state flags (stato_centrale)."""
        low = c.PANEL_STATE_BOOT_SAMPLE
        for on, bit in (
            (self.installer_enabled, c.PANEL_STATE_INSTALLER_ENABLED),
            (self.panel_dislodged, c.PANEL_STATE_PANEL_DISLODGED),
            (self.panel_open, c.PANEL_STATE_PANEL_OPEN),
        ):
            if on:
                low |= bit
        flags = 0
        for on, bit in (
            (self.restart_unacknowledged, c.PANEL_STATE_RESTART_UNACKNOWLEDGED),
            (not self.armed_areas(), c.PANEL_STATE_NO_AREA_ARMED),
            (self.internet_enabled, c.PANEL_STATE_INTERNET_ENABLED),
            (self.in_programming, c.PANEL_STATE_PROGRAMMING),
            (not self.voice_board, c.PANEL_STATE_NO_VOICE_BOARD),
        ):
            if on:
                flags |= bit
        return bytes((low, flags))

    def eeprom_image(self) -> bytearray:
        """Build the EEPROM contents from the configuration and the event log."""
        image = bytearray(0x20000)
        lay = self.layout

        def put(address: int, data: bytes) -> None:
            image[address : address + len(data)] = data

        if self.block_arming_when_not_ready:
            put(lay.general_options_address + 1, b"\x20")
        for kind, numbers in self.peripherals.items():
            offset, length = c.PERIPHERAL_BITMAPS[kind]
            bitmap = sum(1 << number for number in numbers)
            put(c.EEPROM_PERIPHERALS + offset, bitmap.to_bytes(length, "little"))
        for index, pin in enumerate(self.pins):
            put(lay.eeprom_pins + index * c.PIN_LENGTH, encode_pin(pin))
        put(lay.eeprom_pins + lay.codes * c.PIN_LENGTH, encode_pin(self.installer_pin))
        for index, record in enumerate(self.code_records):
            put(lay.eeprom_codes + index * lay.code_record_length, record)
        for index, areas in enumerate(self.zone_areas):
            options = self.zone_options.get(index, (0, 0))
            record = (
                areas.to_bytes(2, "little")
                + bytes((0, *options))
                + bytes(c.ZONE_RECORD_LENGTH - 5)
            )
            record = self.zone_records.get(index, record)
            put(lay.eeprom_zones + index * c.ZONE_RECORD_LENGTH, record)
        for index, terminal_type in enumerate(self.terminal_types):
            built = bytearray(c.TERMINAL_RECORD_LENGTH)
            built[9:11] = bytes(self.output_programming.get(index, (0, 0)))
            built[c.TERMINAL_TYPE_OFFSET] = terminal_type
            record = self.terminal_records.get(index, bytes(built))
            put(lay.eeprom_terminals + index * c.TERMINAL_RECORD_LENGTH, record)
        put(lay.eeprom_physical_map, bytes(self.physical_map))
        put(lay.eeprom_fixed_outputs, self.fixed_output_records)
        if lay.eeprom_extra_output_options is not None:
            put(
                lay.eeprom_extra_output_options,
                bytes(
                    int(index in self.home_automation)
                    for index in range(lay.terminals + 3)
                ),
            )
        for index in range(lay.areas):
            record = self.area_records.get(index, AREA_RECORD)
            put(lay.eeprom_areas + index * len(AREA_RECORD), record)
        for index, record in enumerate(self.scenario_records):
            put(lay.eeprom_scenario_modes + index * lay.scenario_record_length, record)
        for register, (offset, count) in lay.labels.items():
            names = self.labels.get(register, [])
            data = b"".join(
                _label(names[i] if i < len(names) else "") for i in range(count)
            )
            put(lay.label_bank + offset, data)
        for index, event in enumerate(self.events):
            if event is not None:
                put(lay.eeprom_events + index * c.EVENT_RECORD_LENGTH, event.to_bytes())
        for keypad in range(lay.keypads):
            block = self.thermostat_blocks.get(keypad, c.FACTORY_THERMOSTAT_BLOCK)
            put(lay.eeprom_thermostats + c.THERMOSTAT_BLOCK_LENGTH * keypad, block)
        for address, data in self.eeprom_extra.items():
            put(address, data)
        return image

    def thermostat_head(self, keypad: int) -> bytes:
        """Bytes 0-2 of a keypad's thermostat block: mode, season, setpoint."""
        start = self.layout.eeprom_thermostats + c.THERMOSTAT_BLOCK_LENGTH * keypad
        return self.eeprom_read(start, 3)

    def encode_keypad_status(self) -> bytes:
        """RAM 0x1FF2: keypads enabled, thermostats on, seasons and modes."""
        enabled = sum(1 << k for k in self.peripherals.get("keypads", []))
        on = sum(1 << k for k in self.thermostats_on)
        seasons = 0
        mode_bytes = bytearray(15)
        for keypad in range(min(self.layout.keypads, 15)):
            mode, season, _ = self.thermostat_head(keypad)
            seasons |= (season & 1) << keypad
            mode_bytes[keypad] = mode
        return (
            enabled.to_bytes(2, "little")
            + on.to_bytes(2, "little")
            + seasons.to_bytes(2, "little")
            + bytes(mode_bytes)
        )

    def eeprom_read(self, address: int, length: int) -> bytes:
        """Read EEPROM using a 24-bit address."""
        return bytes(self.eeprom_image()[address : address + length])

    # ---------------------------------------------------------------- encoders

    def encode_area_status(self) -> bytes:
        """Reply of RAM 0x2000: area mode nibbles, then five 16-bit area masks."""
        modes = bytearray(
            b"\x44" * self.layout.area_mode_bytes
        )  # unused nibbles read as 4
        for index, mode in enumerate(self.area_modes):
            shift = 4 if index % 2 else 0
            modes[index // 2] = modes[index // 2] & ~(0x0F << shift) | mode << shift
        masks = (
            self.area_alarm,
            self.area_tamper,
            self.area_alarm_memory,
            self.area_tamper_memory,
            self.area_auto_arm,
        )
        return bytes(modes) + b"".join(mask.to_bytes(2, "little") for mask in masks)

    def encode_zone_state(self) -> bytes:
        """Reply of RAM 0x2001: 2 bits per zone, four zones per byte, LSB first."""
        out = bytearray(self.layout.zone_state_length - 1)
        for zone, state in enumerate(self.zone_states):
            out[zone // 4] |= state << (2 * (zone % 4))
        return bytes(out) + bytes((self.zone_state_tail,))

    def encode_zone_inclusion(self) -> bytes:
        """Reply of RAM 0x2002: 1 bit per zone (1 = included), then unknown bytes."""
        return _bitmap(self.zone_included, self.layout.zone_bitmap_length, pad=True) + (
            self.zone_inclusion_tail
        )

    def encode_zone_memory(self) -> bytes:
        """Reply of RAM 0x2003: zone alarm memory, unknown bytes, output image."""
        output_bits = [
            self.outputs.get(terminal, 0) > 0
            for terminal in range(self.layout.terminals)
        ] + list(self.fixed_outputs)
        output_length = self.layout.zone_memory_length - self.layout.output_image_offset
        return (
            _bitmap(self.zone_memory, self.layout.zone_bitmap_length)
            + self.zone_memory_middle
            + _bitmap(output_bits, output_length)
        )

    def not_ready_zones(self, selector: int, length: int) -> bytes:
        """Reply of RAM 0x1FF9: zones that would stop a scenario or an area arming.

        Bit 7 set: the scenario of bits 0-4 in its programmed modes; clear:
        the 0-based area of bits 0-4 in the mode of bits 5-6 (total, partial,
        instant). Each zone is judged as the panel does (see _zone_blocks);
        extra_not_ready adds zones of an area being armed, forced_ready
        leaves zones out, whatever their state.
        """
        index = selector & 0x1F
        if selector & 0x80:
            target = self._scenario_actions(self.scenario_records[index])
        else:
            target = {index + 1: ((selector >> 5) & 3) + 1}
        armed = {
            area
            for area, mode in target.items()
            if mode in (c.MODE_AWAY, c.MODE_STAY, c.MODE_INSTANT)
        }
        bits = [
            zone not in self.forced_ready
            and (
                self._zone_blocks(zone, target)
                or (
                    zone in self.extra_not_ready
                    and any(self.zone_areas[zone] >> (area - 1) & 1 for area in armed)
                )
            )
            for zone in range(self.layout.zones)
        ]
        return _bitmap(bits, length)

    def _zone_record(self, zone: int) -> bytes:
        """A zone's record as the EEPROM holds it (see eeprom_image)."""
        options = self.zone_options.get(zone, (0, 0))
        built = self.zone_areas[zone].to_bytes(2, "little") + bytes((0, *options))
        return self.zone_records.get(zone, built)

    def _is_zone(self, zone: int) -> bool:
        """A zone of an input, input/output or double terminal; the second
        zone of a terminal only for a double one."""
        terminals = self.layout.terminals
        if zone >= terminals:
            return self.terminal_types[zone - terminals] == c.TERMINAL_DOUBLE
        return self.terminal_types[zone] in (
            c.TERMINAL_INPUT,
            c.TERMINAL_IN_OUT,
            c.TERMINAL_DOUBLE,
        )

    def _zone_blocks(self, zone: int, target: dict[int, int]) -> bool:
        """Whether the not-ready reply lists a zone for target (area -> mode).

        In steps: the zone must count at all (a type that can stop arming,
        not at rest, included, not in test, a zone terminal, not
        autobypass); then the areas the target changes; then its kind.
        """
        record = self._zone_record(zone)
        mask = int.from_bytes(record[0:2], "little")
        zone_type, options, options2 = record[2], record[3], record[4]
        no_arming_if_not_ready = bool(options2 & 0x02)
        interior = bool(options & 0x01)
        if not mask or options & 0x02:  # no areas, or autobypass
            return False
        if zone_type >= 6 or (zone_type in (4, 5) and not no_arming_if_not_ready):
            return False
        if (
            self.zone_states[zone] == c.ZONE_REST
            or not self.zone_included[zone]
            or options & 0x10  # test
            or not self._is_zone(zone)
        ):
            return False
        viewable = False
        if no_arming_if_not_ready:
            kind = "always"
        elif zone_type in (1, 3):  # delayed, route
            kind = "entry_exit"
        else:
            viewable = zone_type == 2
            kind = "interior" if interior else "always"
        arming_modes = (c.MODE_AWAY, c.MODE_STAY, c.MODE_INSTANT)
        changing = {
            area: mode
            for area, mode in target.items()
            if mode and mode != self.area_modes[area - 1]
        }
        zone_areas = [a for a in range(1, self.layout.areas + 1) if mask >> (a - 1) & 1]
        if any(changing.get(area) == c.MODE_DISARMED for area in zone_areas):
            return False
        if not any(changing.get(area) in arming_modes for area in zone_areas):
            return False
        if not all(
            changing.get(area) in arming_modes
            or self.area_modes[area - 1] in arming_modes
            for area in zone_areas
        ):
            return False
        partial = any(
            mode in (c.MODE_STAY, c.MODE_INSTANT) for mode in changing.values()
        )
        if kind == "interior" and partial:
            return False
        if kind != "entry_exit" and not viewable:
            return True
        if any(changing.get(area) == c.MODE_INSTANT for area in zone_areas):
            return not (zone_type == 3 and interior)
        return viewable

    def active_scenario_for(self, area_mask: int) -> int:
        """Reply of RAM 0x1FFB: scenario matching the current state of the areas."""
        if self.active_scenario is not None:
            return self.active_scenario
        for index, record in enumerate(self.scenario_records):
            actions = {
                area: action
                for area, action in self._scenario_actions(record).items()
                if area_mask >> (area - 1) & 1
            }
            if actions and all(
                self.area_modes[area - 1] == action for area, action in actions.items()
            ):
                return index
        return c.NO_SCENARIO

    def output_detail(self, pin_index: int, terminal: int) -> bytes:
        """Reply of RAM 0x1FFD: type, two 16-bit values, phase, level, status.

        Left filled with 0xFF for an output the code may not drive, or a
        terminal that is no output, as the panel does.
        """
        if (
            pin_index >= self.layout.codes
            or terminal >= self.layout.terminals
            or self.terminal_types[terminal] not in _SWITCHED_OUTPUTS
            or not self._may_drive(pin_index, terminal)
        ):
            return b"\xff" * 8
        value = self.outputs.get(terminal, 0)
        kind = 7 if self._is_dimmer(terminal) else 5
        return bytes((kind, 0, 0, 0, 0, 0, value & 0x7F, 1 if value else 0))

    def _output_mask(self, code: int) -> bytes:
        start = c.CODE_OUTPUT_MASK_OFFSET
        return self.code_records[code][
            start : start + self.layout.code_output_mask_length
        ]

    def _may_drive(self, code: int, terminal: int) -> bool:
        return bool(self._output_mask(code)[1 + terminal // 8] >> terminal % 8 & 1)

    def _is_dimmer(self, terminal: int) -> bool:
        options = self.output_programming.get(terminal, (0, 0))[1]
        return self.terminal_types[terminal] == c.TERMINAL_OUT_DIMMING or bool(
            options & 0x40
        )

    def event_text(self, index: int) -> bytes:
        """Reply of RAM 0x1FFF: an event with its texts already resolved."""
        event = self.events[index % self.layout.event_ring_size]
        if event is None:
            return bytes(c.EVENT_TEXT_LENGTH)
        area_names = self.labels.get(c.RAM_LABELS_AREAS, [])
        out = bytearray(c.EVENT_TEXT_LENGTH)
        out[0:4] = event.timestamp.to_bytes(4, "little")
        out[4:6] = event.areas.to_bytes(2, "little")
        out[6:22] = _label(event.text)
        out[26:42] = _label(event.agent_text)
        out[46:62] = _label(event.location_text)
        for area in range(15):
            name = (
                area_names[area]
                if event.areas >> area & 1 and area < len(area_names)
                else ""
            )
            out[66 + 20 * area : 82 + 20 * area] = _label(name)
        return bytes(out)

    def event_pointers(self) -> bytes:
        """Reply of RAM 0x1FFE: head and tail of the event ring."""
        return self.event_head.to_bytes(2, "little") + self.event_tail.to_bytes(
            2, "little"
        )

    def keypad_temperature(self, keypad: int) -> bytes | None:
        """Peripheral read of a keypad temperature, tenths of a degree; None
        for a keypad that does not answer."""
        if keypad in self.silent_keypads:
            return None
        if keypad in self.keypad_temperatures:
            tenths = round(self.keypad_temperatures[keypad] * 10)
            return tenths.to_bytes(2, "little", signed=True)
        raw = self.keypad_temperature_raw.get(keypad, c.NO_SENSOR_TEMPERATURE)
        return raw.to_bytes(2, "little")

    # ---------------------------------------------------------------- commands

    def _code_index(self, pin: bytes) -> int | None:
        for index, stored in enumerate(self.pins):
            if stored is not None and encode_pin(stored) == pin:
                return index
        return None

    def _code_area_mask(self, code: int) -> int:
        return int.from_bytes(self.code_records[code][0:2], "little")

    def _zone_open_in_area(self, zone: int, area: int) -> bool:
        return (
            self.zone_included[zone]
            and self.zone_states[zone] != c.ZONE_REST
            and bool(self.zone_areas[zone] >> (area - 1) & 1)
        )

    def _area_has_open_zones(self, area: int) -> bool:
        return any(
            self._zone_open_in_area(zone, area) for zone in range(self.layout.zones)
        )

    def _blocks_arming(self, area: int) -> bool:
        return self.block_arming_when_not_ready and self._area_has_open_zones(area)

    def _scenario_actions(self, record: bytes) -> dict[int, int]:
        actions = {}
        for area in range(1, self.layout.areas + 1):
            byte = record[(area - 1) // 2]
            action = byte >> 4 if area % 2 == 0 else byte & 0x0F
            if action:
                actions[area] = action
        return actions

    def _log(self, areas: int, agent: int, code: int, text: str) -> None:
        if self.layout.firmware_51:
            code = _fw51_event(code)
        self.events[self.event_head] = EventRecord(
            timestamp=self.clock,
            areas=areas,
            agent=agent,
            location=c.LOCATION_NETWORK,
            code=code,
            text=text,
        )
        self.event_head = (self.event_head + 1) % self.layout.event_ring_size

    def execute_arm(self, payload: bytes) -> int:
        """Register 0x2006: PIN + one nibble per area."""
        code = self._code_index(payload[0:6])
        if code is None:
            return c.RESULT_INVALID_CODE
        requested = self._scenario_actions(payload[6:14])
        allowed = self._code_area_mask(code)
        if any(not allowed >> (area - 1) & 1 for area in requested):
            return c.RESULT_CODE_NOT_ENABLED
        if any(
            action != c.MODE_DISARMED and self._blocks_arming(area)
            for area, action in requested.items()
        ):
            return c.RESULT_OPEN_ZONES
        armed = disarmed = 0
        for area, action in requested.items():
            self.area_modes[area - 1] = action
            if action == c.MODE_DISARMED:
                disarmed |= 1 << (area - 1)
            else:
                armed |= 1 << (area - 1)
        self.active_scenario = None
        if armed:
            self._log(
                armed, code, c.EVENT_AREA_ARMED | c.EVENT_ACTIVATION, "Area armed"
            )
        if disarmed:
            self._log(
                disarmed,
                code,
                c.EVENT_AREA_DISARMED | c.EVENT_ACTIVATION,
                "Area disarmed",
            )
        return c.RESULT_OK

    def execute_reset(self, payload: bytes) -> int:
        """Register 0x2008: PIN + 16-bit area mask.

        Only the areas the code may use are reset; with none of them in the
        mask the command is refused.
        """
        code = self._code_index(payload[0:6])
        if code is None:
            return c.RESULT_INVALID_CODE
        areas = int.from_bytes(payload[6:8], "little") & self._code_area_mask(code)
        if not areas:
            return c.RESULT_OPEN_ZONES  # "code not enabled" for this command
        self._reset_areas(areas, code)
        return c.RESULT_OK

    def _reset_areas(self, areas: int, code: int) -> None:
        """The area reset of 0x2008 and 0x200B: a live alarm ends, the
        memories are cleared."""
        self.area_alarm &= ~areas
        self.area_alarm_memory &= ~areas
        self.area_tamper_memory &= ~areas
        for zone in range(self.layout.zones):
            if self.zone_areas[zone] & areas:
                self.zone_memory[zone] = False
        self._log(areas, code, c.EVENT_AREA_RESET | c.EVENT_ACTIVATION, "Area reset")

    def execute_bypass(self, payload: bytes) -> int:
        """Register 0x2009: PIN + physical slot + second-zone flag + action."""
        code = self._code_index(payload[0:6])
        if code is None:
            return c.RESULT_INVALID_CODE
        slot, second, action = payload[6], payload[7], payload[8]
        if slot >= self.layout.physical_slots:
            return c.RESULT_SLOT_OUT_OF_RANGE
        terminal = self.physical_map[slot]
        if terminal == 0xFF:
            return c.RESULT_SLOT_NOT_CONNECTED
        if self.terminal_types[terminal] == c.TERMINAL_NULL:
            return c.RESULT_NULL_TERMINAL
        if second and self.terminal_types[terminal] != c.TERMINAL_DOUBLE:
            return c.RESULT_DOUBLE_ZONE
        zone = terminal + (self.layout.terminals if second else 0)
        if not self.zone_areas[zone] & self._code_area_mask(code):
            return c.RESULT_NO_AREAS
        exclude = action == 1
        if self.zone_included[zone] != exclude:
            return c.RESULT_ALREADY_IN_STATE
        self.zone_included[zone] = not exclude
        self._log(
            self.zone_areas[zone],
            zone,
            c.EVENT_ZONE_BYPASS | (c.EVENT_ACTIVATION if exclude else 0),
            "Zone bypassed" if exclude else "Zone included",
        )
        return c.RESULT_OK

    def execute_output(self, payload: bytes) -> int:
        """Register 0x2007: PIN + OUTPUT + value.

        OUTPUT 0-2 are always O1-O3; 3 or more is a physical slot. The code's
        output mask, "already in the requested state" and the lock are
        checked in this order, as the firmware does.
        """
        code = self._code_index(payload[0:6])
        if code is None:
            return c.RESULT_INVALID_CODE
        output, value = payload[6], payload[7]
        if output < 3:
            if not self._output_mask(code)[0] >> output & 1:
                return c.RESULT_NOT_ENABLED
            if self.fixed_outputs[output] == (value > 0):
                return c.RESULT_ALREADY_IN_STATE
            if self.outputs_locked:
                return c.RESULT_OUTPUT_LOCKED
            self.fixed_outputs[output] = value > 0
            return c.RESULT_OK
        if output >= self.layout.physical_slots:
            return c.RESULT_SLOT_OUT_OF_RANGE
        terminal = self.physical_map[output]
        if terminal == 0xFF:
            return c.RESULT_SLOT_NOT_CONNECTED
        if self.terminal_types[terminal] == c.TERMINAL_NULL:
            return c.RESULT_NULL_TERMINAL
        if self.terminal_types[terminal] not in _SWITCHED_OUTPUTS:
            return c.RESULT_NOT_ENABLED
        if not self._may_drive(code, terminal):
            return c.RESULT_NOT_ENABLED
        if not self._is_dimmer(terminal):
            value = 1 if value else 0
        if self.outputs.get(terminal, 0) == value:
            return c.RESULT_ALREADY_IN_STATE
        if self.outputs_locked:
            return c.RESULT_OUTPUT_LOCKED
        self.outputs[terminal] = value
        return c.RESULT_OK

    def execute_scenario(self, payload: bytes) -> int:
        """Register 0x200A: PIN + scenario number.

        Areas the code may not use are left as they are; a scenario that
        changes areas, none of them the code's, is refused.
        """
        code = self._code_index(payload[0:6])
        if code is None:
            return c.RESULT_INVALID_CODE
        scenario = payload[6]
        if scenario >= c.NUM_SCENARIOS:
            return c.RESULT_CODE_NOT_ENABLED
        allowed = self._code_area_mask(code)
        programmed = self._scenario_actions(self.scenario_records[scenario])
        actions = {
            area: action
            for area, action in programmed.items()
            if allowed >> (area - 1) & 1
        }
        if programmed and not actions:
            return c.RESULT_CODE_NOT_ENABLED
        if any(
            action != c.MODE_DISARMED and self._blocks_arming(area)
            for area, action in actions.items()
        ):
            return c.RESULT_OPEN_ZONES
        for area, action in actions.items():
            self.area_modes[area - 1] = action
        self.active_scenario = scenario
        areas = sum(1 << (area - 1) for area in actions)
        self._log(areas, scenario, c.EVENT_SCENARIO | c.EVENT_ACTIVATION, "Scenario")
        return c.RESULT_OK

    def execute_stop(self, payload: bytes) -> int:
        """Register 0x200B: PIN + 0 (stop sirens) or 1 (clear call queue).

        "Stop sirens" is the area reset of every area the code may use; the
        installer code (not a user code here) gets result 1.
        """
        code = self._code_index(payload[0:6])
        if code is None:
            return c.RESULT_INVALID_CODE
        if payload[6] == 1:
            self.calls_cleared += 1
        else:
            every_area = (1 << self.layout.areas) - 1
            self._reset_areas(self._code_area_mask(code) & every_area, code)
        return c.RESULT_OK

    # ------------------------------------------------------------ inspection

    def armed_areas(self) -> list[int]:
        """1-based numbers of the areas not disarmed."""
        return [
            index + 1
            for index, mode in enumerate(self.area_modes)
            if mode not in (c.MODE_DISARMED, c.MODE_NONE)
        ]

    def area_numbers(self, mask: int) -> list[int]:
        """1-based area numbers of a mask."""
        return _mask_bits(mask, self.layout.areas)


_SWITCHED_OUTPUTS = (c.TERMINAL_OUTPUT, c.TERMINAL_IN_OUT, c.TERMINAL_OUT_DIMMING)


def _fw51_event(code: int) -> int:
    """A firmware 6 event code (with its activation bit) as firmware 5.1 logs it.

    Firmware 5.1 has no "area disarmed" event: it logs the end of "area
    armed" instead.
    """
    if code == c.EVENT_AREA_DISARMED | c.EVENT_ACTIVATION:
        return c.EVENT_AREA_ARMED
    return c.FW51_EVENT_CODES[code & 0x7F] | (code & c.EVENT_ACTIVATION)


def panel_1050() -> PanelState:
    """A 1050 configured like the panel the captures in captures.py come from."""
    state = PanelState()

    state.pins[0:3] = ["1234", "4321", "5678"]
    state.code_records[0] = captures.CODE_RECORD_0_REPLY[:-1]
    state.code_records[1] = captures.CODE_RECORD_1_REPLY[:-1]
    state.code_records[2] = (0x0001).to_bytes(2, "little") + bytes(
        c.CODE_RECORD_LENGTH - 2
    )

    # Physical slots 0-34 carry logical terminals 0-34; two keypad terminals
    # sit at slots 110 and 112 (logical 35 and 36).
    state.physical_map = list(captures.PHYSICAL_MAP_REPLY[:-1])
    for terminal in range(37):
        state.terminal_types[terminal] = c.TERMINAL_INPUT

    # Area of each zone (bitmask). Zone 20 is in area 1, zone 24 in area 4 and
    # zone 36 in area 7, as in the captured events.
    for zone in range(37):
        if zone < 20:
            area = 1
        elif zone < 23:
            area = 2
        elif zone < 28:
            area = 4
        elif zone < 32:
            area = 5
        elif zone < 35:
            area = 6
        elif zone == 35:
            area = 7
        else:
            area = 3
        state.zone_areas[zone] = 1 << (area - 1)

    prefix = captures.SCENARIO_MODES_PREFIX
    for index in range(len(prefix) // c.SCENARIO_RECORD_LENGTH):
        start = index * c.SCENARIO_RECORD_LENGTH
        state.scenario_records[index] = prefix[start : start + c.SCENARIO_RECORD_LENGTH]

    state.labels = {
        c.RAM_LABELS_AREAS: [f"Area {n}" for n in range(1, c.NUM_AREAS + 1)],
        c.RAM_LABELS_ZONES: [f"Zone {n}" for n in range(1, c.NUM_ZONES + 1)],
        c.RAM_LABELS_CODES: ["Master"]
        + [f"User {n}" for n in range(2, c.NUM_CODES + 1)],
        c.RAM_LABELS_KEYPADS: ["Tast Zona Giorno", "Tast Garage"],
        c.RAM_LABELS_SCENARIOS: [
            f"Scenario {n}" for n in range(1, c.NUM_SCENARIOS + 1)
        ],
        c.RAM_LABELS_READERS: ["PK Giorno", "PK Garage"],
        c.RAM_LABELS_KEYS: ["Key Anna", "Key Marco"],
        c.RAM_LABELS_EXPANDERS: ["Exp Kitchen"],
        c.RAM_LABELS_TIMERS: ["Timer 1"],
        c.RAM_LABELS_SIRENS: ["Outdoor siren"],
        # Phone number 12 is the cloud's slot, named so by the installer
        # software in cloud mode; the others have no name
        c.RAM_LABELS_PHONES: [""] * 11 + ["Cloud"],
    }
    # Two keypads, three readers (the third without a name), one expander
    # and one siren
    state.peripherals = {
        "keypads": [0, 1],
        "readers": [0, 1, 2],
        "expanders": [0],
        "sirens": [0],
    }
    state.keypad_temperatures = {0: 24.5, 1: 27.7}

    # Captured events, newest at ring index 467 (head 0x01D4, tail 0x01D5).
    samples = sorted(
        (
            EventRecord.from_bytes(bytes.fromhex(raw)[:9], text)
            for raw, text in captures.EVENT_SAMPLES
        ),
        key=lambda event: event.timestamp,
    )
    state.event_head = 0x01D4
    state.event_tail = 0x01D5
    for offset, event in enumerate(reversed(samples)):
        state.events[(state.event_head - 1 - offset) % c.EVENT_RING_SIZE] = event

    return state


def panel_10100() -> PanelState:
    """A 10100 (firmware 6.x) with every area, 60 input terminals and scenarios.

    Not from captures: a made-up configuration. PINs as on
    the 1050 fake; code 0 (1234) has all 15 areas, code 1 (4321) areas 1-7,
    code 2 (5678) area 15 only. Zone n (0-based) is in area n % 15 + 1;
    terminals 0-59 are inputs on physical slots 0-59.
    """
    lay = c.LAYOUT_10100
    state = PanelState(layout=lay)

    state.pins[0:3] = ["1234", "4321", "5678"]
    for code, mask in enumerate((0x7FFF, 0x007F, 0x4000)):
        state.code_records[code] = mask.to_bytes(2, "little") + bytes(
            lay.code_record_length - 2
        )

    for terminal in range(60):
        state.terminal_types[terminal] = c.TERMINAL_INPUT
        state.physical_map[terminal] = terminal
    for zone in range(lay.zones):
        state.zone_areas[zone] = 1 << (zone % lay.areas)

    def scenario(modes: dict[int, int]) -> bytes:
        record = bytearray(lay.scenario_record_length)
        for area, mode in modes.items():
            shift = 4 if area % 2 == 0 else 0
            record[(area - 1) // 2] |= mode << shift
        return bytes(record)

    every_area = range(1, lay.areas + 1)
    state.scenario_records[0] = scenario(dict.fromkeys(every_area, c.MODE_AWAY))
    state.scenario_records[1] = scenario(dict.fromkeys(every_area, c.MODE_DISARMED))
    state.scenario_records[2] = scenario({15: c.MODE_AWAY})

    state.labels = {
        c.RAM_LABELS_AREAS: [f"Area {n}" for n in range(1, lay.areas + 1)],
        c.RAM_LABELS_ZONES: [f"Zone {n}" for n in range(1, lay.zones + 1)],
        c.RAM_LABELS_CODES: ["Master"] + [f"User {n}" for n in range(2, lay.codes + 1)],
        c.RAM_LABELS_KEYPADS: [f"Keypad {n}" for n in range(1, 4)],
        c.RAM_LABELS_SCENARIOS: [
            f"Scenario {n}" for n in range(1, c.NUM_SCENARIOS + 1)
        ],
    }
    # Keypads 1-3 and 15, readers 1 and 30, expanders 1 and 40
    state.peripherals = {
        "keypads": [0, 1, 2, 14],
        "readers": [0, 29],
        "expanders": [0, 39],
    }
    state.active_scenario = None
    return state


def _small_panel(lay: c.Layout) -> PanelState:
    """A 505 or 515 (firmware 6.x), made up like panel_10100.

    PINs as on the 1050 fake; code 0 (1234) has all 5 areas, code 1 (4321)
    areas 1-2, code 2 (5678) area 5. Every terminal is an input on the
    physical slot of the same number; zone n (0-based) is in area
    n % 5 + 1. Scenario 1 arms every area, 2 disarms them, 3 arms area 5.
    """
    state = PanelState(layout=lay)

    state.pins[0:3] = ["1234", "4321", "5678"]
    for code, mask in enumerate((0x1F, 0x03, 0x10)):
        state.code_records[code] = mask.to_bytes(2, "little") + bytes(
            lay.code_record_length - 2
        )

    for terminal in range(lay.terminals):
        state.terminal_types[terminal] = c.TERMINAL_INPUT
        state.physical_map[terminal] = terminal
    for zone in range(lay.terminals):
        state.zone_areas[zone] = 1 << (zone % lay.areas)

    def scenario(modes: dict[int, int]) -> bytes:
        record = bytearray(lay.scenario_record_length)
        for area, mode in modes.items():
            shift = 4 if area % 2 == 0 else 0
            record[(area - 1) // 2] |= mode << shift
        return bytes(record)

    every_area = range(1, lay.areas + 1)
    state.scenario_records[0] = scenario(dict.fromkeys(every_area, c.MODE_AWAY))
    state.scenario_records[1] = scenario(dict.fromkeys(every_area, c.MODE_DISARMED))
    state.scenario_records[2] = scenario({5: c.MODE_AWAY})

    state.labels = {
        c.RAM_LABELS_AREAS: [f"Area {n}" for n in range(1, lay.areas + 1)],
        c.RAM_LABELS_ZONES: [f"Zone {n}" for n in range(1, lay.zones + 1)],
        c.RAM_LABELS_CODES: ["Master"] + [f"User {n}" for n in range(2, lay.codes + 1)],
        c.RAM_LABELS_KEYPADS: ["Keypad 1", "Keypad 2"],
        c.RAM_LABELS_EXPANDERS: ["Exp 1"],
        c.RAM_LABELS_SCENARIOS: [
            f"Scenario {n}" for n in range(1, c.NUM_SCENARIOS + 1)
        ],
    }
    # Keypads 1-2 and 5, reader 10, expanders 1 and 4 (the 505's last)
    state.peripherals = {
        "keypads": [0, 1, 4],
        "readers": [9],
        "expanders": [0, 3],
    }
    state.area_records[1] = bytes((0x1E, 0x1E, 0x00, 0x03, 0x00, 0x05, 0xA0))
    state.active_scenario = None
    return state


def panel_505() -> PanelState:
    """A 505 (firmware 6.x): 5 areas, 10 terminals (20 zones)."""
    return _small_panel(c.LAYOUT_505)


def panel_515() -> PanelState:
    """A 515 (firmware 6.x): 5 areas, 20 terminals (40 zones)."""
    return _small_panel(c.LAYOUT_515)


def panel_1050_fw51() -> PanelState:
    """The 1050 fake on firmware 5.12: the same configuration at the 5.1x
    addresses, labels in bank 0, an empty 500-event log.
    """
    return replace(
        panel_1050(),
        layout=c.LAYOUT_1050_FW51,
        firmware="5.12 01050  ",
        events=[None] * c.LAYOUT_1050_FW51.event_ring_size,
        event_head=0,
        event_tail=0,
    )


def panel_505_fw51() -> PanelState:
    """The 505 fake on firmware 5.12."""
    state = _small_panel(c.LAYOUT_505_FW51)
    state.firmware = "5.12 00505  "
    return state


# The demo's names on the Italian pages' screenshots: the same panel, with
# the names an Italian installer would program
DEMO_NAMES_IT = {
    "Ground floor": "Piano terra",
    "First floor": "Primo piano",
    "Garage": "Garage",
    "Garden": "Giardino",
    "Office": "Ufficio",
    "Front door": "Porta ingresso",
    "Hall motion": "Movim. ingresso",
    "Kitchen window": "Finestra cucina",
    "Lounge window": "Finestra salotto",
    "Bedroom window": "Finestra camera",
    "Landing motion": "Movim. corridoio",
    "Bathroom window": "Finestra bagno",
    "Garage door": "Porta garage",
    "Garage motion": "Movim. garage",
    "Garden barrier": "Barriera esterna",
    "Office door": "Porta ufficio",
    "Kitchen smoke": "Fumo cucina",
    "Lounge shutter": "Tapparella sala",
    "Garden lights": "Luci giardino",
    "Gate": "Cancello",
    "Porch light": "Luce portico",
    "Master": "Master",
    "Family": "Famiglia",
    "User": "Utente",
    "Key": "Chiave",
    "Hall keypad": "Tastiera atrio",
    "Garage keypad": "Tastiera garage",
    "Garage reader": "Lettore garage",
    "Bedroom expander": "Espans. camera",
    "Evening timer": "Timer sera",
    "Main siren": "Sirena esterna",
    "Away": "Fuori",
    "Night": "Notte",
    "Disarm": "Disinserito",
    "Garage only": "Solo garage",
    "Holiday": "Vacanza",
    "Office closed": "Ufficio chiuso",
}


def panel_demo(language: str = "en") -> PanelState:
    """A made-up 1050 (firmware 6.07) with plain names, for the documentation.

    Nothing comes from captures. Five named areas; twelve zones, among them a
    double terminal (its second zone is 54), a shock sensor and a 24-hour
    smoke detector; three home automation outputs (on/off, a 3 s monostable
    and a dimmer); six scenarios. Wired as a house would be: zones 5-7 and
    the dimmer on the bedroom expander, the garage door on the garage
    keypad, the rest on the panel board. Areas have their own delays (the
    garden armed by the evening timer), some zones options (chime, interior,
    unbypassable, ...), and the Night and Holiday scenarios switch on the
    porch light and the gate; codes "Master" (PIN 1234, every area and
    the outputs) and "Family" (PIN 5678, areas 1-2). With ``language="it"``
    the same panel has Italian names (``DEMO_NAMES_IT``).
    """
    state = PanelState()
    terminals = c.NUM_TERMINALS

    areas = ["Ground floor", "First floor", "Garage", "Garden", "Office"]
    # (terminal, name, area, zone type, balancing, sensor byte, terminal type)
    nc, double_eol, double_zone = 1, 3, 4
    instant, delayed, h24 = 0, 1, 4
    shock = 0x40
    inputs = [
        (0, "Front door", 1, delayed, nc, 0, c.TERMINAL_INPUT),
        (1, "Hall motion", 1, instant, double_eol, 0, c.TERMINAL_INPUT),
        (2, "Kitchen window", 1, instant, nc, 0, c.TERMINAL_INPUT),
        (3, "Lounge window", 1, instant, double_zone, 0, c.TERMINAL_DOUBLE),
        (4, "Bedroom window", 2, instant, nc, 0, c.TERMINAL_INPUT),
        (5, "Landing motion", 2, instant, double_eol, 0, c.TERMINAL_INPUT),
        (6, "Bathroom window", 2, instant, nc, shock, c.TERMINAL_INPUT),
        (7, "Garage door", 3, delayed, nc, 0, c.TERMINAL_INPUT),
        (8, "Garage motion", 3, instant, double_eol, 0, c.TERMINAL_INPUT),
        (9, "Garden barrier", 4, instant, nc, 0, c.TERMINAL_INPUT),
        (10, "Office door", 5, delayed, nc, 0, c.TERMINAL_INPUT),
        (11, "Kitchen smoke", 1, h24, nc, 0, c.TERMINAL_INPUT),
    ]
    # Physical slot of each terminal: panel board 0-9, the bedroom expander
    # 10-14, the garage keypad (keypad 2) 112-113
    slots = {0: 0, 1: 1, 2: 2, 3: 3, 8: 4, 9: 5, 10: 6, 11: 7, 20: 8, 21: 9}
    slots |= {4: 10, 5: 11, 6: 12, 22: 13, 7: 112}
    for terminal, slot in slots.items():
        state.physical_map[slot] = terminal
    # Zone options (byte 3, byte 4) by terminal: front door chime and last
    # exit zone; motion sensors interior; garage door entry time 2; garden
    # barrier autobypass; kitchen smoke unbypassable and a fault zone
    zone_options = {
        0: (0x08, 0x08),
        1: (0x01, 0),
        2: (0x08, 0),
        5: (0x01, 0),
        7: (0, 0x04),
        8: (0x01, 0),
        9: (0x02, 0),
        11: (0x04, 0x40),
    }
    zone_names = [""] * c.NUM_ZONES
    for terminal, name, area, zone_type, balancing, sensor, kind in inputs:
        state.terminal_types[terminal] = kind
        state.terminal_records[terminal] = (
            bytes(5) + bytes((balancing, sensor)) + bytes(4) + bytes((kind,))
        )
        state.zone_areas[terminal] = 1 << (area - 1)
        options, options2 = zone_options.get(terminal, (0, 0))
        state.zone_records[terminal] = bytes(
            (1 << (area - 1), 0, zone_type, options, options2, 3, 5, 30, 1)
        )
        zone_names[terminal] = name
    # The second zone of the double terminal 4 (zone 54)
    second = 3 + terminals
    state.zone_areas[second] = 1
    state.zone_records[second] = bytes((1, 0, instant, 0, 0, 3, 5, 30, 1))
    zone_names[second] = "Lounge shutter"

    # Home automation outputs: Garden lights (on/off), Gate (3 s monostable),
    # Porch light (dimmer)
    outputs = {20: "Garden lights", 21: "Gate", 22: "Porch light"}
    for terminal, name in outputs.items():
        state.terminal_types[terminal] = c.TERMINAL_OUTPUT
        zone_names[terminal] = name
    state.terminal_types[22] = c.TERMINAL_OUT_DIMMING
    state.output_programming[21] = (0x03, 0x02)  # 3 s, monostable
    state.home_automation = set(outputs)

    state.pins[0:2] = ["1234", "5678"]
    master = bytearray(c.CODE_RECORD_LENGTH)
    master[0:2] = (0x1F).to_bytes(2, "little")
    for terminal in outputs:
        master[c.CODE_OUTPUT_MASK_OFFSET + 1 + terminal // 8] |= 1 << (terminal % 8)
    state.code_records[0] = bytes(master)
    state.code_records[1] = (0x03).to_bytes(2, "little") + bytes(
        c.CODE_RECORD_LENGTH - 2
    )

    def scenario(modes: dict[int, int]) -> bytes:
        record = bytearray(c.SCENARIO_RECORD_LENGTH)
        for area, mode in modes.items():
            record[(area - 1) // 2] |= mode << (4 if area % 2 == 0 else 0)
        return bytes(record)

    every_area = range(1, len(areas) + 1)
    state.scenario_records[0] = scenario(dict.fromkeys(every_area, c.MODE_AWAY))
    state.scenario_records[1] = scenario(
        {1: c.MODE_STAY, 2: c.MODE_DISARMED, 3: c.MODE_AWAY, 4: c.MODE_AWAY}
    )
    state.scenario_records[2] = scenario(dict.fromkeys(every_area, c.MODE_DISARMED))
    state.scenario_records[3] = scenario({3: c.MODE_AWAY})
    state.scenario_records[4] = scenario(dict.fromkeys(every_area, c.MODE_AWAY))
    state.scenario_records[5] = scenario({5: c.MODE_AWAY})
    # The output a scenario switches on (last byte): Night the porch light
    # (output 23), Holiday the gate (22)
    for index, output in ((1, 23), (4, 22)):
        record = bytearray(state.scenario_records[index])
        record[-1] = output
        state.scenario_records[index] = bytes(record)

    # Area delays: exit, entry, entry 2 (time bytes, bit 7 minutes), pre-arm
    # warning, reserved, patrol (minutes), options (bits 0-3 timer, 5 reset
    # alarm memory on arming, 6 auto-arm partial, 7 clear call queue)
    state.area_records = {
        0: bytes((30, 20, 0, 10, 0, 0, 0x20)),
        1: bytes((30, 20, 0, 10, 0, 0, 0x00)),
        2: bytes((45, 30, 15, 0, 0, 0, 0x80)),
        3: bytes((0, 0, 0, 0, 0, 0, 0x41)),
        4: bytes((60, 30, 0, 10, 0, 20, 0x00)),
    }

    state.labels = {
        c.RAM_LABELS_AREAS: areas
        + [f"Area {n}" for n in range(len(areas) + 1, c.NUM_AREAS + 1)],
        c.RAM_LABELS_ZONES: zone_names,
        c.RAM_LABELS_CODES: ["Master", "Family"]
        + [f"User {n}" for n in range(3, c.NUM_CODES + 1)],
        c.RAM_LABELS_KEYPADS: ["Hall keypad", "Garage keypad"],
        c.RAM_LABELS_READERS: ["Garage reader"],
        c.RAM_LABELS_KEYS: ["Key 1", "Key 2"],
        c.RAM_LABELS_EXPANDERS: ["Bedroom expander"],
        c.RAM_LABELS_TIMERS: ["Evening timer"],
        c.RAM_LABELS_SIRENS: ["Main siren"],
        c.RAM_LABELS_SCENARIOS: [
            "Away",
            "Night",
            "Disarm",
            "Garage only",
            "Holiday",
            "Office closed",
        ]
        + [f"Scenario {n}" for n in range(7, c.NUM_SCENARIOS + 1)],
    }
    state.peripherals = {
        "keypads": [0, 1],
        "readers": [0],
        "expanders": [0],
        "sirens": [0],
    }
    # The hall keypad's thermostat heats to 21.0 in manual; the garage
    # keypad's is off
    state.keypad_temperatures = {0: 20.4, 1: 12.8}
    hall = bytearray(c.THERMOSTAT_BLOCK_LENGTH)
    hall[0:3] = bytes((1, 0, 110))  # manual, winter, 21.0
    state.thermostat_blocks = {0: bytes(hall)}
    state.thermostats_on = {0}

    # A short event log: the house armed in the evening, disarmed this morning
    evening = state.clock - 13 * 3600
    for offset, (areas_mask, code, text) in enumerate(
        [
            (0x1F, c.EVENT_SCENARIO | c.EVENT_ACTIVATION, "Scenario"),
            (0x1F, c.EVENT_AREA_ARMED | c.EVENT_ACTIVATION, "Area armed"),
        ]
    ):
        state.events[offset] = EventRecord(
            evening + offset, areas_mask, 0, c.LOCATION_NETWORK, code, text
        )
    state.events[2] = EventRecord(
        state.clock - 3600,
        0x1F,
        1,
        c.LOCATION_NETWORK,
        c.EVENT_AREA_DISARMED | c.EVENT_ACTIVATION,
        "Area disarmed",
    )
    state.event_head = 3
    if language == "it":
        state.labels = {
            block: [_italian(name) for name in names]
            for block, names in state.labels.items()
        }
    return state


def _italian(name: str) -> str:
    """A demo name in Italian; numbered placeholders keep their number."""
    if name in DEMO_NAMES_IT:
        return DEMO_NAMES_IT[name]
    word, _, number = name.rpartition(" ")
    if word in DEMO_NAMES_IT and number.isdigit():
        return f"{DEMO_NAMES_IT[word]} {number}"
    return name
