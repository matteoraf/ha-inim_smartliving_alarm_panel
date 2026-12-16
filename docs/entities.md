# Entities { #entities }

Your panel appears in Home Assistant as one device, named as you chose at setup. Its entities are the areas, zones, scenarios and outputs you import, plus a few sensors about the panel itself. Open the device page from **Settings** → **Devices & services** → **Inim SmartLiving Alarm**.

## What you get { #what-you-get }

| Part | Entities | What you do with them |
|---|---|---|
| [The panel](#the-alarm-panel) | an alarm panel | Arm and disarm with the alarm panel card, using your scenarios |
| [Each area](#areas) | a switch, an arming mode select, three binary sensors | Arm or disarm the area; see alarm, tamper and alarm memory |
| [Each zone](#zones) | a binary sensor, a switch, two more binary sensors | See whether the zone is open; bypass it; see tamper and alarm memory |
| [Each scenario](#scenarios) | a button, a binary sensor | Run the scenario; see whether it is active |
| [Each output](#outputs) | a switch, or a light for dimmers | Switch or dim the output |
| [Each keypad thermostat](#thermostats) | a climate entity, a temperature sensor | Set the temperature, heat or cool, the program; see the room temperature |
| [The panel's state](#sensors) | sensors | The event log, the active scenario, firmware and model |
| [The panel's faults](#faults) | binary sensors, a sensor | See the panel's faults, the tamper of its own box and its supply voltage |
| [Sirens and calls](#sirens-and-calls) | two buttons | Stop the sirens and reset the alarms; clear the telephone call queue |
| [The panel's events](#panel-events) | six event entities | Alarms, tamper, faults, arming, bypass and access, as the panel logs them: triggers for automations |
| [Diagnostics](#diagnostic-and-configuration-entities) | sensors, binary sensors, a select, a button, a switch | The user code, the devices found, programming mode, system reports, re-reading the configuration, slow polling mode |

For example, the tile cards of an area: its arming mode, its switch and its alarm memory.

![Tile cards for an area](images/area-card-light.webp#only-light){ width="400" }
![Tile cards for an area](images/area-card-dark.webp#only-dark){ width="400" }

!!! note "Entity IDs"

    Entity IDs start with your panel's name: with the name *Home*, area 1's switch is `switch.home_area_1`. The tables below give the end of each ID; *N* is the area, zone or scenario number (scenario IDs count from 0). Names are shown after the panel's name, in your Home Assistant language; *(name)* is the item's name on the panel, shown when it has one. Every entity is enabled by default, except **Diagnostics level**.

## The alarm panel { #the-alarm-panel }

| ID ends with | Name | States |
|---|---|---|
| `alarm_control_panel.…` | the panel's name | armed home, armed away, armed night, armed vacation, armed custom bypass, disarmed, triggered |

The alarm panel arms and disarms with the scenarios you mapped in the [options](options.md#initial-options). Use it with Home Assistant's alarm panel card. No code is asked, except from [restricted users](#restricted-users).

??? note "How the state is worked out"

    *   *Triggered* while any area is in alarm.
    *   Otherwise the mode whose scenario is active on the panel, for example *Armed night*.
    *   A scenario active on the panel that is not mapped to a mode shows as *Armed custom bypass*. *Armed custom bypass* is also shown when the state of the areas matches no scenario.
    *   Without a mapped Disarm scenario, the state is unknown when no mapping matches.
    *   The state follows the scenario mapping: map as Disarm the scenario that disarms all your areas, otherwise a disarmed panel is not shown as *Disarmed*.
    *   Only the arm modes with a mapped scenario are offered. Disarming or arming without a mapped scenario fails with a message (*"No scenario is mapped to … choose one in the integration options"*).

## Areas { #areas }

| ID ends with | Name | States | Device class |
|---|---|---|---|
| `switch.…_area_N` | Area N (*name*) | on when armed in any mode | – |
| `select.…_area_N_arming_mode` | Area N arming mode (*name*) | Disarmed, Armed total, Armed partial, Armed instant | – |
| `binary_sensor.…_area_N_alarm` | Area N alarm (*name*) | on while the area is in alarm | safety |
| `binary_sensor.…_area_N_tamper` | Area N tamper (*name*) | on while the area is in tamper | tamper |
| `binary_sensor.…_area_N_triggered` | Area N alarm memory (*name*) | on after an alarm, until the memory is reset | safety |

*   **The switch** arms the area when you turn it on and disarms it when you turn it off. It arms in the area's own mode set under **Area switches arm mode per area**, else in **Area switches default arm mode** (total by default).
*   **The arming mode select** arms the area in the mode you choose, or disarms it. If the panel refuses, an error says why. It is unknown while the panel reports none of the four modes.
*   **The alarm memory** stays on after an alarm until it is reset (see [Resetting the alarm memory](actions-events.md#resetting-the-alarm-memory)). Home Assistant shows the safety class as *Unsafe* while it is on.

Arming from the switch or the select checks the zones first: see [Zones not ready](actions-events.md#zones-not-ready).

??? note "Attributes of the area entities"

    | Attribute | On | Values |
    |---|---|---|
    | `area_id` | all area entities | the area's number |
    | `area_name` | all area entities | the area's name on the panel |
    | `status_text` | switch | `armed`, `disarmed`, `unknown`; `Unknown` when the panel reports no state for the area |
    | `arming_mode` | switch | `total`, `partial`, `instant`, `disarmed`, `unknown` |
    | `tamper_memory` | alarm memory | `true` when the area also has a tamper memory |
    | `exit_time` | arming mode select | time to leave after arming, for example `120 s` or `2 min` |
    | `entry_time` | arming mode select | time to disarm after a delayed zone opens |
    | `entry_time_2` | arming mode select | the second entry time, used by zones with the `entry_time_2` option, or `not used` |
    | `pre_arm_warning_time` | arming mode select | in minutes, for example `3 min` |
    | `patrol_time` | arming mode select | in minutes |
    | `timer_program` | arming mode select | the arm/disarm timer program, or `none` |
    | `reset_alarm_memory_on_arming` | arming mode select | `true` or `false` |
    | `auto_arm_partial` | arming mode select | `true` or `false` |
    | `clear_call_queue_on_disarm` | arming mode select | `true` or `false` |

    The switch shows `status_text` and `arming_mode` once the panel's state has been read. The select's delays and options are as programmed on the panel; they are not shown for panels handled with another model's layout (see [Known limitations](limitations.md)).

## Zones { #zones }

Only zones that exist on the panel get entities: zones of input, input/output and double terminals. Output terminals (for example a siren) and unused terminals have none. Zones 1 to N are the zones of the panel's N terminals (50 on the SmartLiving 1050, 100 on the 10100); a double terminal *n* also has a second zone, numbered N + *n* (51 to 100 on the 1050, 101 to 200 on the 10100).

| ID ends with | Name | States | Device class |
|---|---|---|---|
| `binary_sensor.…_zone_N` | Zone N (*name*) | on while the zone is in alarm (open) | guessed, see below |
| `binary_sensor.…_zone_N_triggered` | Zone N alarm memory (*name*) | on after the zone raised an alarm, until the memory is reset | problem |
| `binary_sensor.…_zone_N_tamper` | Zone N tamper (*name*) | on while the zone is in tamper or short circuit | tamper |
| `switch.…_zone_N` | Zone N included (*name*) | on: included; off: bypassed | – |

*   **The zone sensor** is on while the zone is open or in alarm. A short circuit or tamper shows in its `status_text` and in the zone's tamper sensor.
*   **The zone switch** bypasses the zone when you turn it off, and includes it again when you turn it on.

??? note "Device class of the zone sensor"

    A wired zone does not tell the panel what detector it has, so the device class is a guess from the zone's programming:

    | Zone programming | Device class |
    |---|---|
    | shock sensor | vibration |
    | roller-blind sensor, normally open or normally closed contact, single EOL balancing | opening |
    | double EOL balancing | motion |
    | anything else | none |

    If the guess is wrong, change it in Home Assistant: open the entity's settings and pick **Show as**.

The zone sensor's attributes are the zone's programming, as read from the panel. Open the sensor, then the menu (⋮) → **Details**:

![A zone's attributes](images/zone-attributes.webp){ width="480" }

??? note "Attributes of the zone entities"

    | Attribute | On | Values |
    |---|---|---|
    | `zone_id` | all zone entities | the zone's number |
    | `zone_name` | all zone entities | the zone's name on the panel |
    | `status_text` | sensor, tamper | `clear`, `alarmed`, `short`, `tamper`; `Unknown` when the panel reports no state |
    | `test` | sensor | `true` while the zone is in test |
    | `internal_index` | sensor, switch | the position of the zone's terminal in the panel's terminal list (0-based), used by the bypass switch; not shown when the terminal is not in the list |
    | `tamper_memory` | alarm memory | `true` when the zone's terminal has a tamper memory (both zones of a double terminal share it) |
    | `zone_type` | sensor | `instant`, `delayed`, `viewable_delayed`, `route`, `24_hour`, `automation`, `arm`, `disarm`, `switch`, `arm_disarm`, `patrol`, `emergency_exit_without_call`, `emergency_exit`; a number for a value not listed here |
    | `assigned_areas` | sensor | the numbers of the zone's areas |
    | `alarm_cycles` | sensor | how many times the zone can raise an alarm, or `unlimited` |
    | `sensor_kind` | sensor | `generic`, `roller_blind`, `shock` |
    | `alarm_pulse_duration` | sensor | generic sensors only: for example `300 ms` or `20 s` (the panel counts in steps of 15 ms or of 10 s) |
    | `shock_sensitivity` | sensor | shock sensors only: 0 to 40 |
    | `pulse_window_time` | sensor | the time in which pulses are counted, for example `30 s` or `1 min` |
    | `pulse_count` | sensor | how many pulses in that time raise the alarm |
    | `balancing` | sensor | `normally_open`, `normally_closed`, `single_eol`, `double_eol`, `double_zone`, `double_zone_eol`, `personalized` |
    | `terminal_index` | sensor | the zone's terminal (0-based) |
    | `terminal_type` | sensor | `input`, `output`, `in_out`, `double`, `null`, `out_dimming`, `out_dac`, `out_analog`, `out_not_enabled` |
    | `second_zone` | sensor | `true` for the second zone of a double terminal |
    | `interior` | sensor | `true` or `false` |
    | `autobypass` | sensor | bypassed by the panel when its areas arm while it is open |
    | `unbypassable` | sensor | `true` or `false` |
    | `chime` | sensor | `true` or `false` |
    | `test_programmed` | sensor | `true` or `false` |
    | `autobypass_no_reinclude` | sensor | autobypassed and not included again when back at rest |
    | `no_arming_if_not_ready` | sensor | stops arming in every mode, when the panel refuses arming with zones not ready |
    | `entry_time_2` | sensor | uses the area's second entry time |
    | `last_exit_zone` | sensor | `true` or `false` |
    | `reinclude_on_disarm` | sensor | `true` or `false` |
    | `hold_up` | sensor | `true` or `false` |
    | `fault_zone` | sensor | `true` or `false` |

    The programming attributes (from `zone_type` on) are not shown when the panel data stored for the zone cannot be read; use **Re-read panel configuration** then. Options that only apply to wireless zones are not shown.

## Scenarios { #scenarios }

| ID ends with | Name | States |
|---|---|---|
| `button.…_scenario_N` | Activate scenario N (*name*) | – |
| `binary_sensor.…_scenario_N_active` | Scenario N active (*name*) | on while the scenario is the active one on the panel |

*   **The button** runs the scenario. If it fails (a zone not ready, or the panel refuses), an error and a persistent notification give the reason. A scenario that changes areas, none of them your user code's, gets no button (see [Items outside your user code](#items-outside-your-user-code)).
*   For scenarios, *N* is the scenario number minus 1: scenario 1 is `scenario_0`. Area and zone numbers, and the `scenario` field of the `activate_scenario` action, start from 1.

??? note "Attributes of the scenario entities"

    | Attribute | On | Values |
    |---|---|---|
    | `scenario_index` | button, binary sensor | the scenario number minus 1 |
    | `scenario_name` | button, binary sensor | the scenario's name on the panel |
    | `area_actions_details` | button | what the scenario does to each area, by area number: `keep`, `total`, `partial`, `instant`, `disarm`, `unknown` |

## Items outside your user code { #items-outside-your-user-code }

Commands are sent with the user code of your PIN, and the panel carries out only what that code may do (see the *User code* sensor under [Diagnostic and configuration entities](#diagnostic-and-configuration-entities)). The integration follows the same rules, so a command the panel would refuse is not sent:

*   **Areas outside the code** keep their switch, arming mode select and binary sensors, so you still see their state. Turning the switch on or off, or choosing a mode, gives the error *User code … may not operate …*, and nothing is sent.
*   **Zones in none of the code's areas** keep their sensors and switch; bypassing or including such a zone gives the same error.
*   **Scenarios** change only the areas of your user code: the panel leaves the other areas as they are. A scenario that changes areas, none of them the code's, gets no button (its *active* binary sensor stays); mapped to an alarm panel mode, it fails with the same error.
*   **Outputs** your user code may not switch are not offered (see [Outputs](#outputs)).
*   **A user code tied to a timer** works only while that timer is on: the `timer` attribute of the *User code* sensor names it.

The code's remote access option and its type do not change what Home Assistant offers.

## Restricted users { #restricted-users }

Users you pick under [Restricted users](options.md#restricted-users) in the options, for example a wall tablet's, disarm, and if you choose, arm, only from the [alarm cards](alarm-cards.md#restricted-users), with a code. For them:

*   **The alarm panel** shows no keypad; disarming (and arming, if chosen) without a code is refused with *Not allowed for restricted users: use the alarm cards*.
*   **Area switches, arming mode selects, scenario buttons and Stop sirens and reset alarms** refuse what needs the code with the same error. So does turning off a zone's *Included* switch while one of the zone's areas is armed; including a zone, and *Clear call queue*, stay open.
*   **Outputs** (switches and dimmer lights) refuse in both directions, with *Outputs are not available to restricted users*. Home Assistant cannot hide an entity from one user: they still see its state.
*   **Thermostats** stay open.

Other users, automations and bridges are not restricted. A bridge such as HomeKit acts without a user, so an output exposed there can be switched by anyone who reaches that bridge.

## Sensors { #sensors }

| ID ends with | Name | State |
|---|---|---|
| `sensor.…_event_log` | Event log | the position of the newest event in the panel's log |
| `sensor.…_active_scenario` | Active scenario | the active scenario's name and index, for example `Night (Index 1)`, or `No scenario matches` |

*   **The event log** keeps the recent events, with the names programmed on the panel: who did it and where. It keeps its last events while the panel cannot be reached. To show it on a dashboard, see [The event log on a dashboard](actions-events.md#the-event-log-on-a-dashboard).

The events and their keys are in the sensor's attributes: open the sensor, then the menu (⋮) → **Details**:

![The event log's attributes: each event with its description, key, code, how it happened, who did it and the areas](images/event-log-attributes.webp){ width="480" }

??? note "The event log in detail"

    The state is the position of the newest event in the panel's event log: 0 to 999, or 0 to 499 on panels that keep 500 events (the SmartLiving 505 and 515, and the 1050 on firmware 5.1). It starts again from 0 when the log wraps around, so it changes with every new event. Before the first read it is `Unknown Index`.

    | Attribute | Values |
    |---|---|
    | `event_log` | the recent events, newest first (see below) |
    | `event_log_count_current` | how many events are in `event_log` now |
    | `event_log_size_configured` | the **Number of events to keep in the log** option |
    | `latest_event_description` | the newest event's description, in English |
    | `latest_event_timestamp` | the newest event's time |

    The `event_log` list is not kept in Home Assistant's history (the recorder): it can be larger than the recorder keeps, and after a restart the list is read again from the panel, which keeps its own log. Dashboards, templates and automations read it as usual; the other attributes are kept in the history.

    Each event in `event_log` has:

    | Key | Values |
    |---|---|
    | `timestamp` | the event's time: the panel's clock read in Home Assistant's time zone, with daylight saving time |
    | `description` | what happened, in English, the name the panel gives the event, for example `Area armed in away mode`; `(ended)` is added when the panel logs the end of something, for example `Zone alarm (ended)` |
    | `description_local` | the same in Home Assistant's language (English or Italian), for example `Inserimento effettivo di area` or `Allarme zona (ripristino)` |
    | `event` | the event's key, the same in every language: use it in automations, for example `area_armed_in_away_mode`, `zone_alarm`; `detector_dusty` for an output fault the installer set to report a dirty smoke detector; `free_event` and `unknown` for events without a name |
    | `code` | the event's code in firmware 6 numbering (0 to 113), also on firmware 5.1 panels; a code firmware 6 does not name can be 114 to 127; empty (`null`) for the free events only firmware 5.1 has |
    | `ended` | `true` when the panel logs the end of something (an alarm, a bypass, a fault); `false` when it starts or happens |
    | `via` | how it happened, for the events that tell: `keypad_code`, `reader_key`, `remote` (the app, the cloud, Home Assistant or the installer software), `command_zone`, `patrol_time`, `timer`, `keypad_shortcut`, `telephone`, `user_code` (a zone bypassed by a user), `automatic` (a zone bypassed by the panel) |
    | `authorized_by` | the user code or key that did it, by name |
    | `device` | the keypad or reader, by name; `Remote` for commands from the app, the cloud, Home Assistant or the installer software; `From telephone`; `Location N` when the panel logs a place this event does not use |
    | `affected_areas` | the areas, by name; `None` when no area is concerned |
    | `zone` | the zone, for zone events |
    | `scenario` | the scenario, for scenario events |
    | `keypad`, `reader`, `expander`, `siren`, `timer` | the device the event is about (a tamper, a loss, a timer), by name |
    | `phone_number` | the phone number a call was made to, by the name it has on the panel (only the name, never the number), for example `Cloud`; `Number 12` when it has none |
    | `emergency_key`, `programmable_event` | the object the event is about, by number (*Emergency key 1*, *Programmable event 2*): their names are not read from the panel |
    | `number` | the number of a panic or periodic event, as the panel shows it, for example `001` |
    | `authorized_id`, `device_id` | the numbers of the user code or key, and of the keypad or reader (hexadecimal) |
    | `raw_hex_data` | the event as stored by the panel |

    Keys that do not apply to an event are left out. *Remote*, *From telephone* and the `via` values are the integration's own words: the panel leaves those places blank.

    The panel logs an arming as the end of the last disarming and a disarming as the end of the last arming: each disarming adds *Area armed in away mode (ended)* (or *in stay mode*) next to *Area disarmed*, and each arming adds *Area disarmed (ended)*.

??? note "The active scenario in detail"

    The state is the active scenario's name followed by its index (0-based). It is `No scenario matches` when the state of the areas matches no scenario, `Scenario N (Index n)` for a scenario without a name, `Unknown Scenario (Index n)` for an index the panel does not have, and `Unknown (No data)` before the panel has been read.

    | Attribute | Values |
    |---|---|
    | `active_scenario_index` | the index alone; empty when no scenario matches |
    | `raw_active_scenario_hex` | the panel's raw value |

## Faults and supply voltage { #faults }

What the panel reports about itself: its faults, the tamper of its own box and its supply voltage. They are read with the panel state (every 60 seconds by default, see [Polling](options.md#polling)) and after each command sent from Home Assistant.

| ID ends with | Name | State |
|---|---|---|
| `binary_sensor.…_fault` | Fault | on while the panel reports any of its faults |
| `binary_sensor.…_panel_open` | Panel open | on while the panel's cover is open |
| `binary_sensor.…_panel_dislodged` | Panel dislodged | on while the panel is off the wall |

Each fault also has a sensor of its own, on while the panel reports it: *Zone fuse fault*, *IBUS fuse fault*, *Battery failure*, *Mains failure*, *Telephone line down*, *Radio jamming*, *Low battery wireless zone*, *Wireless zone loss*, *GSM fault*, *Detector dusty*, *Zone fault*, *Siren fault*, *Tamper or device loss*, *Power supply fault* and *IP connection lost*. They are in the *Diagnostic* section of the device page, with *Supply voltage* and *Installer enabled* (see [Diagnostic and configuration entities](#diagnostic-and-configuration-entities)).

??? note "The faults in detail"

    | Attribute | On | Values |
    |---|---|---|
    | `faults` | Fault | the keys of the faults the panel reports, for example `[battery_failure, mains_failure]`; empty when there are none. They are the ends of the sensors' IDs, and the same keys as the *Faults* event entity's events where one exists |

    *   **These sensors and the *Faults* event entity**: the [event entity](#panel-events) tells each fault when the panel logs it, when it starts and when it ends, within the event log's reading interval (10 seconds by default). These sensors show what the panel reports now. Trigger an automation on the event entity to act at once; use these sensors in conditions and on dashboards. The two can differ for a while: the installer may have turned off the logging of some events, and a fault that starts and ends between two reads only shows as events.
    *   **Telephone line down** is reported only when the installer has turned on the supervision of the telephone line; **GSM fault** only on a panel with a GSM module. **Low battery wireless zone** and **Wireless zone loss** are on while at least one wireless zone has a low battery or is lost; **Zone fault** while zones of the *fault* type have a fault memory.
    *   **Tamper or device loss** is on while the tamper or the loss of the panel or of a peripheral goes on; **Panel open** and **Panel dislodged** tell the panel's own tamper.
    *   **Supply voltage** is shown with one decimal and kept in the long-term statistics. The panel itself reports *Battery failure* and *Power supply fault*; for a threshold of your own, use a numeric state trigger, for example:

        ```yaml
        triggers:
          - trigger: numeric_state
            entity_id: sensor.home_supply_voltage
            below: 12.5
            for: "00:10:00"
        ```

        Replace `sensor.home_supply_voltage` with your sensor's entity ID.

    *   **Installer enabled**: the installer code works only while a user allows it (from a keypad or the Inim app).
    *   These entities are not created for panels handled with the SmartLiving 1050's layout (other models, firmware 5.0x).

## Sirens and calls { #sirens-and-calls }

Two buttons send the panel's commands for sirens and telephone calls, as the Inim app does. They are in the *Controls* section of the device page; add them to a dashboard or press them from an automation or script with the `button.press` action.

| ID ends with | Name | What it does |
|---|---|---|
| `button.…_stop_sirens` | Stop sirens and reset alarms | resets the alarm of every area your user code may use: an alarm in progress ends, which turns the sirens off, and the alarm memory is cleared. The same command as *Stop sirens* in the Inim app |
| `button.…_clear_call_queue` | Clear call queue | clears the telephone calls the panel has still to make, for example after a false alarm |

??? note "Details"

    *   **Only the areas of your user code** are reset (see the *User code* sensor); the others are left as they are, without an error. The areas stay armed or disarmed as they are.
    *   **The panel logs the reset**: the [event log](#sensors) and the *Arming* [event entity](#panel-events) show *Area alarm memory reset* for the areas of your user code. Clearing the call queue logs nothing.
    *   **If what caused the alarm is still there**, for example a zone still open in an armed area, the panel can raise the alarm again.
    *   **Stop sirens and reset alarms or the Alarm Reset action**: both reset the alarm memory; see [Resetting the alarm memory](actions-events.md#resetting-the-alarm-memory) for the difference.
    *   **The call queue cannot be read**, so nothing shows whether calls are waiting. The [event log](#sensors) shows the calls the panel makes, and the *Faults* [event entity](#panel-events) tells when the call queue is full. If the installer set an area to clear the call queue on disarm (the area's `clear_call_queue_on_disarm` attribute), disarming that area clears it too.
    *   **Asking before pressing**: a button runs as soon as it is pressed. On a dashboard, a card can ask first:

        ```yaml
        type: button
        entity: button.home_stop_sirens
        tap_action:
          action: perform-action
          perform_action: button.press
          target:
            entity_id: button.home_stop_sirens
          confirmation: true
        ```

        Replace `button.home_stop_sirens` with your button's entity ID.

    *   If the panel refuses the command (the PIN is no longer a valid user code), or is in programming mode, an error says why.

## Diagnostic and configuration entities { #diagnostic-and-configuration-entities }

These are shown in the *Diagnostic* and *Configuration* sections of the device page.

| ID ends with | Name | State |
|---|---|---|
| `button.…_reread_panel_configuration` | Re-read panel configuration | reads the panel configuration again and reloads; administrators only (see [Setup](setup.md#re-reading-the-panel-configuration)) |
| `sensor.…_firmware_version` | Firmware version | the panel's firmware, for example `6.07`; created when the panel reports it |
| `sensor.…_system_type` | System type | the panel's model, for example `01050`; created when the panel reports it |
| `sensor.…_user_code` | User code | the name of the user code the PIN belongs to (never the PIN) |
| `sensor.…_peripherals` | Peripherals | how many keypads, readers, expanders and sirens are enabled |
| `binary_sensor.…_programming_mode` | Programming mode | on while the panel is in programming mode |
| `binary_sensor.…_refuses_arming_with_zones_not_ready` | Refuses arming with zones not ready | on when the installer set the panel to refuse arming with zones not ready |
| `sensor.…_supply_voltage` | Supply voltage | the panel's supply voltage, in volts |
| `binary_sensor.…_installer_enabled` | Installer enabled | on while the user allows the installer code |
| `binary_sensor.…_zone_fuse_fault` | Zone fuse fault | on while the panel reports this fault (see [Faults and supply voltage](#faults)) |
| `binary_sensor.…_ibus_fuse_fault` | IBUS fuse fault | on while the panel reports this fault (see [Faults and supply voltage](#faults)) |
| `binary_sensor.…_battery_failure` | Battery failure | on while the panel reports this fault (see [Faults and supply voltage](#faults)) |
| `binary_sensor.…_mains_failure` | Mains failure | on while the panel reports this fault (see [Faults and supply voltage](#faults)) |
| `binary_sensor.…_telephone_line_down` | Telephone line down | on while the panel reports this fault (see [Faults and supply voltage](#faults)) |
| `binary_sensor.…_radio_jamming` | Radio jamming | on while the panel reports this fault (see [Faults and supply voltage](#faults)) |
| `binary_sensor.…_low_battery_wireless_zone` | Low battery wireless zone | on while the panel reports this fault (see [Faults and supply voltage](#faults)) |
| `binary_sensor.…_wireless_zone_loss` | Wireless zone loss | on while the panel reports this fault (see [Faults and supply voltage](#faults)) |
| `binary_sensor.…_gsm_fault` | GSM fault | on while the panel reports this fault (see [Faults and supply voltage](#faults)) |
| `binary_sensor.…_detector_dusty` | Detector dusty | on while the panel reports this fault (see [Faults and supply voltage](#faults)) |
| `binary_sensor.…_zone_fault` | Zone fault | on while the panel reports this fault (see [Faults and supply voltage](#faults)) |
| `binary_sensor.…_siren_fault` | Siren fault | on while the panel reports this fault (see [Faults and supply voltage](#faults)) |
| `binary_sensor.…_tamper_or_device_loss` | Tamper or device loss | on while the panel reports this fault (see [Faults and supply voltage](#faults)) |
| `binary_sensor.…_power_supply_fault` | Power supply fault | on while the panel reports this fault (see [Faults and supply voltage](#faults)) |
| `binary_sensor.…_ip_connection_lost` | IP connection lost | on while the panel reports this fault (see [Faults and supply voltage](#faults)) |
| `select.…_diagnostics_level` | Diagnostics level | Redacted, Full, Full confidential; disabled by default |
| `switch.…_slow_polling_mode` | Slow polling mode | on while the panel is read every 30 seconds by default (**Reading interval in slow polling mode**), so that other apps can connect to the board; SmartLAN/SI only (see [Slow polling mode](options.md#slow-polling-mode)) |

??? note "Details and attributes"

    *   **User code**: commands only work on the areas of this user code (see [Items outside your user code](#items-outside-your-user-code)). Unknown if the PIN matches no user code: commands are refused then. Checked again whenever the integration reloads, and by the configuration check (see [Setup](setup.md#re-reading-the-panel-configuration)).
    *   **Peripherals**: it does not tell whether a device is answering.
    *   **Programming mode**: on while the panel is being programmed from a keypad, or reloading its configuration. Commands are not sent then. It is unavailable for panels handled with the SmartLiving 1050's layout (other models, firmware 5.0x).
    *   **Refuses arming with zones not ready**: read with the panel configuration; unknown until the configuration is read again by this version. See [Zones not ready](actions-events.md#zones-not-ready).
    *   **Slow polling mode**: stays available while the panel cannot be reached, so you can turn it off. It turns itself off at the time in `until`.
    *   **Diagnostics level**: how much the next diagnostics download shows (see [System report](system-report.md)). It goes back to *Redacted* when the integration restarts or reloads, after the readable copy of a Full report has been downloaded, and 10 minutes after a Full report's first download.

    | Attribute | On | Values |
    |---|---|---|
    | `number` | User code | the user code's number |
    | `areas` | User code | the areas it controls, by name |
    | `type` | User code | `standard`, `manager`, `master` |
    | `timer` | User code | the timer the code works with only while it is on, by name; empty if it is not tied to one |
    | `outputs` | User code | the outputs it may switch, by name |
    | `keypads`, `readers`, `expanders`, `sirens` | Peripherals | the names of the enabled devices |
    | `until` | Slow polling mode | when the mode turns itself off; empty while it is off or kept on until turned off |

## Outputs { #outputs }

!!! warning

    An output switches whatever is wired to it: a siren, a lock, a gate, heating. Switching it from Home Assistant, or from an automation, acts on the real device. Before ticking an output, check what it drives.

| ID ends with | Name | States |
|---|---|---|
| `switch.…_`*output name* | the output's name on the panel | on while the panel shows the output active |
| `light.…_`*output name* | the output's name on the panel | on or off, with brightness (dimmers) |

*   **On/off and monostable outputs** are switches. A monostable output switches itself off after its time; the switch shows it off at the next poll.
*   **Dimmers** are lights with brightness. On firmware 6 the level is read from the panel with the zone bypass (every 30 seconds by default, see [Polling](options.md#polling)) and after each change; on firmware 5.1 the panel does not report it, so the brightness is the last one set from Home Assistant.
*   Outputs without a name on the panel are called *Output n*, or *O1* to *O3* for the fixed outputs.
*   Outputs are not available to [restricted users](#restricted-users).

??? note "Which outputs are offered and ticked"

    *   **What is offered**: outputs programmed on the panel as on/off, monostable or dimmer outputs (terminal outputs and O1 to O3) that your user code may switch. Analogue outputs are not offered. A terminal output on one of the panel's first three terminal positions cannot be switched remotely (the panel reserves those numbers for O1 to O3), so it is not listed.
    *   **What is ticked for you**: only the outputs the installer marked as *home automation* outputs in the panel's programming (firmware 6; on firmware 5.1 the integration cannot read this mark, so nothing is ticked). The panel cannot tell what an output drives, so check them, and pick any other outputs yourself, in the setup or later in the options under **Areas, zones, scenarios, outputs and thermostats**. The first time an existing installation shows the outputs in the options, the home automation outputs are ticked there too; after you save, your choice is kept.
    *   **Nothing is switched by itself**: no output is switched at setup, at start, at a reload or when Home Assistant restores its state.
    *   **When the panel refuses**: an output your user code may not switch, or one locked while its areas are armed, gives an error with the reason (see [When the panel refuses a command](troubleshooting.md#when-the-panel-refuses-a-command)). While the panel is in programming mode, no command is sent.

??? note "Attributes of the outputs"

    | Attribute | Values |
    |---|---|
    | `output_number` | the output's number |
    | `kind` | `on_off`, `monostable`, `dimmer` |
    | `terminal_index` | terminal outputs: the terminal (0-based) |
    | `fixed_output` | fixed outputs: 1 to 3 |
    | `monostable_time` | monostable outputs: for example `30 s` |
    | `home_automation` | `true` if the installer marked it as a home automation output; not shown on firmware 5.1 |
    | `normally_closed` | `true` or `false` |
    | `flashing` | `true` or `false` |
    | `buzzer` | `true` or `false` |
    | `keep_on_restoral` | `true` or `false` |
    | `toggle` | `true` or `false` |
    | `relay_use` | `true` or `false` |

## Thermostats { #thermostats }

A keypad with a temperature sensor measures the room temperature, and the panel can use it as a thermostat: it switches heating or cooling through the outputs and notifications programmed on its *Thermostat ON* event. Each keypad whose thermostat you import gets:

| ID ends with | Name | States |
|---|---|---|
| `climate.…_thermostat_N` | Thermostat N (*keypad name*) | off, heat, cool |
| `sensor.…_keypad_N_temperature` | Keypad N temperature (*keypad name*) | the room temperature, in °C |

The keypad's room temperature is also the thermostat's current temperature; the sensor keeps its history as a statistic.

| On the panel | Mode | Preset | Target temperature |
|---|---|---|---|
| Off | off | – | the manual setpoint, kept for when it is turned on |
| Manual | heat (winter) or cool (summer) | *Manual* | the manual setpoint |
| Daily program | heat or cool | *Daily program* | this hour's setpoint of the daily program |
| Weekly program | heat or cool | *Weekly program* | this hour's setpoint of the weekly program |
| Antifreeze | heat | *Antifreeze* | 5.0 °C |

*   **Heat or cool** is the panel's season: winter heats below the target, summer cools above it. Antifreeze always heats. On firmware 6 the card shows whether the thermostat is heating or cooling right now; firmware 5.1 does not report it.
*   **What a change does on the panel**:

    *   **Heat** or **cool** sets the season. From off it also turns the thermostat back to the mode it was last in (manual, daily or weekly program; manual the first time). In antifreeze, **heat** changes nothing (it already heats), and **cool** leaves antifreeze for the mode it was last in, in summer.
    *   **Off** sets the mode to off. A **preset** sets that mode.
    *   **A target temperature** sets the manual setpoint, from 10.0 to 35.5 °C. In a program or antifreeze the thermostat also goes to manual. While it is off, it stays off with the new setpoint kept for later.
*   **The panel acts at its next check of that keypad**, which can take a few minutes: heating or cooling starts or stops then, not at once.
*   **The programs are not changed**: set them at the keypad. The target shown for a program follows Home Assistant's clock; the panel follows its own, so the two can differ for a few minutes if the clocks disagree.
*   **Every change is written to the panel's memory.** Avoid automations that change the target temperature every few minutes.

!!! warning

    Turning a thermostat on raises the panel's *Thermostat ON* event when it calls for heat or cool. Outputs, calls or messages programmed on that event (by your installer, for example a boiler relay) follow it. Before using a thermostat for the first time, check what the panel does with its event.

??? note "Which keypads get a thermostat"

    *   **What is offered**: the enabled keypads.
    *   **What is ticked for you**: the keypads that report a room temperature when the panel is added. An installation from an earlier version checks its keypads once, in the background after its first start, and adds their thermostats then.
    *   **Every keypad with a sensor** gets a thermostat this way, also one whose thermostat you don't use. Untick it in the options under **Areas, zones, scenarios, outputs and thermostats** to remove its entities.
    *   A keypad that stops answering keeps its thermostat; its temperature is unknown until it answers again, and it is asked less often meanwhile.
    *   Checked on a SmartLiving 1050 with firmware 6.07 over SmartLAN/SI, where these changes do not restart the panel. Not tested on a SmartLAN/G board, nor on firmware 5.1.

## Panel events { #panel-events }

What the panel logs reaches Home Assistant as it happens, through six event entities. Each one tells the events of one kind, with the zone, the areas and who did it, and can trigger automations (see [Automations on the panel's events](actions-events.md#automations-on-the-panels-events)).

| ID ends with | Name | Events |
|---|---|---|
| `event.…_events_alarms` | Alarms | zone, area and perimeter alarms and their end, panic, emergency keys, camera alarms |
| `event.…_events_tamper` | Tamper | tamper of terminals, areas, the panel, expanders, keypads, readers, sirens, Nexus, power supplies and video sensors, and their end |
| `event.…_events_faults` | Faults | fuses, battery, mains, power supply and outputs, lost peripherals, radio jamming, wireless zones, the Nexus, telephone line, date and time lost, a full call queue, network connections, and their end |
| `event.…_events_arming` | Arming | arm requests, areas armed, forced arming, failed to arm, not ready to arm, disarmed, alarm memory reset, overtime request, scenario activated |
| `event.…_events_bypass` | Bypass | a zone bypassed, by a user or by the panel itself, and included again |
| `event.…_events_access` | Access | valid and invalid codes and keys, the installer code, programming mode and its end |

*   **The state** is the time Home Assistant was told the last event; the event and its data are the attributes. The entity's card and the logbook show the event in your language.
*   **Only new events are told**, once each, in the order the panel logged them. The events read when Home Assistant starts or the integration is reloaded, and those logged while Home Assistant was not running, are only in the [event log](#sensors). If the installer clears the panel's log, the events it holds then are only listed too.
*   **They arrive within the event log's reading interval** (every 10 seconds by default, in the [Polling](options.md#polling) options), and at once after a command sent from Home Assistant. Areas, zones and alarm memories show changes sooner: use them for automations that must act at once.
*   **The end of an event** (`…_ended`) is told for zone, area and perimeter alarms, tamper, faults, bypass and programming mode: the alarm or fault restored, the zone included again. The panel also logs each arming as the end of the last disarming, and each disarming as the end of the last arming; those ends are not told.
*   **Only in the event log**: the exit, entry and pre-arm times, the chime, real-time zones, the thermostat calling, timers, programmable and periodic events, calls and messages, the date and time changed, credit, and the free events.
*   If more than 50 events are logged between two reads, the newest 50 are told and the log says how many were left out.

The last event and its data are in the entity's attributes: open the entity, then the menu (⋮) → **Details**:

![The Arming entity's details: the last event's type, the scenario, the areas by name and number, its code and the panel's time](images/panel-event-details.webp){ width="480" }

??? note "The panel events in detail"

    The event type (`event_type`) is the event's key, for example `zone_alarm`, or `zone_alarm_ended` for its end: the event log's `event` keys, with `detector_dusty` for an output fault the installer set to report a dirty smoke detector. The event's data:

    | Attribute | Value |
    |---|---|
    | `code` | the event's code, in firmware 6 numbering |
    | `via` | how it happened, as in the event log: `keypad_code`, `remote`, `automatic` for a zone the panel bypassed by itself, … |
    | `zone`, `zone_number` | the zone, by name and number |
    | `areas`, `area_numbers` | the areas concerned, by name and number |
    | `authorized_by` | the user code or key that did it, by name |
    | `device` | the keypad or reader, by name; `Remote`; `From telephone`; `Location N` when the panel logs a place this event does not use |
    | `scenario`, `keypad`, `reader`, `expander`, `siren`, `timer`, `phone_number`, `emergency_key`, `programmable_event` | the object the event is about, by name, as in the event log |
    | `number` | the number of a panic event, as the panel shows it, for example `001` |
    | `panel_time` | when the panel logged it, by the panel's clock |

    Keys that do not apply to an event are left out. The event log's texts (`description`) are not included: Home Assistant shows the event type translated.
