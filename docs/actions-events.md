# Actions and events { #actions-and-events }

This page shows how to arm, disarm and run scenarios from dashboards and automations, and how automations can react to the integration's events. The [reference](#actions) at the end lists every field.

## From a dashboard { #from-a-dashboard }

The integration's own [dashboard](dashboard.md) lays all of this out for you, and follows the options. To build your own:

*   **The integration's cards**: the [alarm cards](alarm-cards.md) show the panel with its scenarios, an area, its zones or the events, and ask before every command, with *Arm anyway* and *Arm with bypass* when zones are not ready.
*   **The whole panel**: add the alarm panel entity to Home Assistant's alarm panel card. Its buttons run the scenarios you mapped in the [options](options.md#initial-options).
*   **One area**: add the area's switch (on arms, off disarms) or its arming mode select (choose the mode). A tile card with the select's options feature shows the modes as a list:

    ![Tile cards for an area](images/area-card-light.webp#only-light){ width="400" }
    ![Tile cards for an area](images/area-card-dark.webp#only-dark){ width="400" }

*   **A scenario**: add its button.
*   **An output**: add its switch or light (see [Outputs](entities.md#outputs)).

## Arming areas from automations { #arming-areas-from-automations }

Use the **Arm area** action to arm or disarm one or more areas of a panel in a single command, so they change together. In the automation editor, add the action **Arm area**, pick the panel, tick the areas and choose the mode:

![The Arm area action](images/action-arm-area.webp){ width="600" }

In YAML, `areas` are the area numbers as on the panel:

```yaml
action: inim_smartliving_alarm.arm_area
data:
  config_entry_id: your_config_entry_id
  areas: [1, 3]
  mode: partial
```

To give each area its own mode in the same command, use `area_modes` instead of `areas` and `mode`; areas left out stay as they are:

```yaml
action: inim_smartliving_alarm.arm_area
data:
  config_entry_id: your_config_entry_id
  area_modes:
    "1": partial
    "2": total
    "5": disarm
```

To run a scenario from an automation, use **Activate scenario** (see [below](#action-activate-scenario)). You can try any action from **Settings** → **Tools** → **Actions** (on versions before 2026.11, **Developer tools** → **Actions**).

## Resetting the alarm memory { #resetting-the-alarm-memory }

After an alarm, the panel keeps the alarm memory of the areas involved until it is reset; the *Area N alarm memory* sensors show it. The **Alarm Reset** action resets every area of the panel that has an alarm or tamper memory:

```yaml
action: inim_smartliving_alarm.alarm_reset
target:
  entity_id: alarm_control_panel.your_panel_name
```

You can call it from a script, an automation or a dashboard button.

The **Stop sirens and reset alarms** button (see [Sirens and calls](entities.md#sirens-and-calls)) resets the alarm too, in a different way:

| | *Alarm Reset* action | *Stop sirens and reset alarms* button |
|---|---|---|
| Areas reset | every area of your user code with an alarm or tamper memory, one command each | every area your user code may use, in one command |
| Needs the panel's state read first | yes: it does nothing until the state has been read | no |
| An area your user code may not use | left as it is, without an error | left as it is, without an error |
| The same as | the area reset of an Inim keypad | *Stop sirens* in the Inim app |

Both end an alarm in progress, which turns the sirens off. From an automation, press the button with:

```yaml
action: button.press
target:
  entity_id: button.your_panel_name_stop_sirens
```

## Zones not ready { #zones-not-ready }

Before it arms an area or runs a scenario, the integration asks the panel which zones are not ready: zones that are not at rest and would be armed. Then the option **When zones are not ready** (in **General settings**) decides:

*   **Refuse** (the default): nothing is sent. You get an error that lists the zones, for example *"Area 3 was not armed because these zones are not ready: Kitchen window (12)"*.
*   **Arm anyway and warn**: the command is sent, and a notification lists the zones. They can set off an alarm unless they are closed or bypassed in time.

    ![The notification after arming with a zone not ready](images/zones-not-ready-notification.webp){ width="480" }

`force: true` on the **Arm area** and **Activate scenario** actions arms anyway for that call, whatever the option says. Disarming is never checked. Either way, the [`inim_smartliving_alarm_zones_not_ready`](#event-zones-not-ready) event fires, for example to announce the open zones.

??? note "Which commands are checked, and the panel's own rule"

    *   **Checked**: the area switch, the arming mode select and **Arm area** (arming an area), and the scenario button, the alarm panel and **Activate scenario** (running a scenario).
    *   **Several areas at once** (**Arm area** with more than one area, or `area_modes`): the panel is asked area by area, and a zone of two of those areas is added from the integration's own reckoning, from the zone programming and the last reading, since neither area's answer lists it while the other is still disarmed.
    *   Zones the panel bypasses by itself when arming (autobypassable zones) are not listed: each comes as a [*Bypass* event](#automations-on-the-panels-events) once the panel has logged it.
    *   The installer can also set the panel itself not to allow arming with zones not ready. The integration reads that setting with the panel configuration and shows it in the *Refuses arming with zones not ready* sensor (and as `panel_refuses_not_ready` in the event). When it is on, the panel refuses such a command even when you arm anyway or use `force`: the integration still sends it, the message says the panel refused it, and the event's `action` is `refused_by_panel`.
    *   The panel's own rule depends on each zone's programming (for example, delayed zones do not stop total arming, and zones with `no_arming_if_not_ready` stop every mode), so it may let through zones the integration lists. When the setting is off, the panel arms whatever the zones' programming says.

## Arm with bypass { #arm-with-bypass }

`bypass_not_ready: true` on **Arm area** or **Activate scenario** bypasses the zones that are not ready, then arms, in the same command session:

```yaml
action: inim_smartliving_alarm.arm_area
data:
  config_entry_id: your_config_entry_id
  areas: [1]
  mode: total
  bypass_not_ready: true
```

*   **Delayed zones are left as they are**: zones of type delayed, delayed viewable and route. Such a zone is usually open because you are walking out; close it before the exit time ends.
*   **Nothing is sent** when a zone to bypass can't be: it is programmed as unbypassable, none of its areas is your user code's, or its terminal is in no physical slot. Nothing is sent either when a delayed zone that is not ready is in an area armed in **instant** mode: instant mode has no exit time, so that zone would stop the arming. The message lists the zones.
*   If the panel refuses a bypass, or the arming fails, the zones bypassed until then are included again, and the action fails with the panel's reason.
*   It can't be used together with `force`.

The [`inim_smartliving_alarm_zones_not_ready`](#event-zones-not-ready) event fires with `action: armed_with_bypass` and the `bypassed` zones, and a notification lists them.

### Included again on disarm { #included-again-on-disarm }

Home Assistant remembers the zones it bypassed this way, also across a restart, and **includes them again as soon as one of their areas is disarmed**, wherever it is disarmed: a keypad, the Inim app, the cloud or Home Assistant. A partial disarm includes only the zones of the areas disarmed.

*   The inclusion is read again just before: a zone already included (by the panel's own programming, or by you) is only forgotten.
*   If the panel can't be reached or is in programming mode, Home Assistant tries again on the next update.
*   If the panel refuses, the zone stays bypassed and a repair lists the zones still bypassed. Include them with their bypass switches; Home Assistant tries again the next time one of their areas is disarmed.
*   Each time zones are included again, the [`inim_smartliving_alarm_zones_not_ready`](#event-zones-not-ready) event fires with `action: reincluded`.

??? note "If an area is disarmed and armed again within a moment"

    Home Assistant sees a disarm when it reads the areas, every 2 seconds by default (see [Polling](options.md#polling)), or once per reading interval in [slow polling mode](options.md#slow-polling-mode). If an area is disarmed and armed again between two reads, the disarm is not seen. A zone is never included while all its areas are armed (an open zone included into armed areas could set off an alarm), so it stays bypassed and is included at the next disarm Home Assistant sees.

## The event log on a dashboard { #the-event-log-on-a-dashboard }

A Markdown card shows the last events of the [event log sensor](entities.md#sensors). Replace `sensor.home_event_log` with your event log sensor's ID:

```yaml
type: markdown
title: Alarm events
content: >-
  {% for e in (state_attr('sensor.home_event_log', 'event_log') or [])[:10] %}
  - {{ as_timestamp(e.timestamp) | timestamp_custom('%d/%m %H:%M') }}
  · {{ e.description_local }}{% if e.authorized_by %} · {{ e.authorized_by }}{% endif %}{% if e.affected_areas and e.affected_areas != 'None' %} · {{ e.affected_areas }}{% endif %}
  {% endfor %}
```

The [events card](alarm-cards.md#events-card) shows the events by day, with filters and every detail of an event.

## Automations on the panel's events { #automations-on-the-panels-events }

The panel's [event entities](entities.md#panel-events) (*Alarms*, *Tamper*, *Faults*, *Arming*, *Bypass*, *Access*) trigger automations when the panel logs something. In the automation editor, add a trigger on the entity's state and, as a condition, the event type you want; the event's data are the entity's attributes. Replace `home` with your panel's name in the entity IDs below.

A notification for each zone alarm, with the zone:

```yaml
triggers:
  - trigger: state
    entity_id: event.home_events_alarms
    not_from: unavailable
conditions:
  - condition: state
    entity_id: event.home_events_alarms
    attribute: event_type
    state: zone_alarm
actions:
  - action: notify.notify
    data:
      message: "Alarm: {{ state_attr('event.home_events_alarms', 'zone') }}"
```

When a fault is over, its end comes with `_ended`, for example `mains_failure_ended` on *Faults*.

Zones the panel bypassed by itself when arming (autobypassable zones that were not at rest) come on *Bypass*, with `via: automatic`:

```yaml
triggers:
  - trigger: state
    entity_id: event.home_events_bypass
    not_from: unavailable
conditions:
  - condition: template
    value_template: >-
      {{ trigger.to_state.attributes.event_type == 'zone_bypassed'
         and trigger.to_state.attributes.via == 'automatic' }}
actions:
  - action: notify.notify
    data:
      message: >-
        {{ trigger.to_state.attributes.zone }} was bypassed by the panel
        when {{ trigger.to_state.attributes.areas | join(', ') }} armed
```

Keep `not_from: unavailable` in the trigger: when Home Assistant starts or the integration is reloaded, each entity comes back from *unavailable* with its last event, which is not a new one. Events arrive within the event log's reading interval (see [Panel events](entities.md#panel-events)).

## Actions { #actions }

None of the actions returns a response. If a command is not carried out, the action fails with a message that says why (see [When the panel refuses a command](troubleshooting.md#when-the-panel-refuses-a-command)).

### Restricted users in actions { #restricted-users-in-actions }

*Arm area*, *Activate scenario* and *Alarm Reset* have a `code` field, needed only when a [restricted user](options.md#restricted-users) runs them, for example from a script started on the wall tablet: for disarming, an alarm reset, a scenario that switches an output, and arming if you chose so. The alarm panel's own actions take the code the same way (`code`). Without it the action fails with *enter the code*; with a wrong one, with *wrong code*.

An automation runs without a user, so it never needs the code, even when a restricted user changed what triggered it. A script started by a user runs as that user.

Home Assistant's recorder keeps the data of every action call, the `code` field included, in its `call_service` events. The alarm cards never put the code there. To keep a script's code out of the database, exclude that event in the recorder's configuration:

```yaml
recorder:
  exclude:
    event_types:
      - call_service
```

### Arm area { #action-arm-area }

`inim_smartliving_alarm.arm_area`: arms or disarms one or more areas of a panel in a single command. Before arming, it checks the zones (see [Zones not ready](#zones-not-ready)).

| Field | Required | Type and values | Default | Example |
|---|---|---|---|---|
| `config_entry_id` | yes | the panel (a list of your panels in the editor) | – | `01J…` |
| `areas` | no | a list of area numbers, as on the panel; the editor lists the imported areas by name; required with `mode`, unless you give `area_modes` | – | `[1, 3]` |
| `mode` | no | `total`, `partial`, `instant`, `disarm`; required with `areas` | – | `partial` |
| `area_modes` | no | instead of `areas` and `mode`: a mode per area number, `total`, `partial`, `instant` or `disarm`; areas left out stay as they are | – | `{"1": "partial", "2": "total"}` |
| `force` | no | `true` arms even if zones are not ready | `false` | `true` |
| `bypass_not_ready` | no | `true` bypasses the zones not ready first (see [Arm with bypass](#arm-with-bypass)); not with `force` | `false` | `true` |
| `code` | no | the code of the [restricted users](#restricted-users-in-actions); needed only from them | – | `"4826"` |

??? note "When it fails"

    *   With several panels, the editor shows each area number with the name it has on every panel that imports it; the panel you pick decides which one is armed.
    *   An area that is not imported from that panel (for example, one you unticked after writing the automation) is refused with a message, and nothing is sent.
    *   An area your user code may not operate is refused with the error *User code … may not operate …*, and nothing is sent. The editor lists only the imported areas your user code may operate (see [Items outside your user code](entities.md#items-outside-your-user-code)).
    *   It also fails when the panel is not found or not loaded, when zones are not ready and the option says *Refuse*, and when the panel refuses the command.

### Activate scenario { #action-activate-scenario }

`inim_smartliving_alarm.activate_scenario`: runs a scenario of the panel. Before running it, it checks the zones (see [Zones not ready](#zones-not-ready)).

| Field | Required | Type and values | Default | Example |
|---|---|---|---|---|
| `config_entry_id` | yes | the panel | – | `01J…` |
| `scenario` | yes | the scenario number, as on the panel (from 1); the editor lists the imported scenarios by name | – | `2` |
| `force` | no | `true` runs it even if zones are not ready | `false` | `true` |
| `bypass_not_ready` | no | `true` bypasses the zones not ready first (see [Arm with bypass](#arm-with-bypass)); not with `force` | `false` | `true` |
| `code` | no | the code of the [restricted users](#restricted-users-in-actions); needed only from them | – | `"4826"` |

```yaml
action: inim_smartliving_alarm.activate_scenario
data:
  config_entry_id: your_config_entry_id
  scenario: 2
```

A scenario that is not imported from that panel is refused with a message. A scenario that changes areas, none of them your user code's, is refused before anything is sent; the editor lists only the imported scenarios that change one of its areas. A failed activation also shows a notification and fires the [`inim_smartliving_alarm_scenario_activation_failed`](#event-scenario-activation-failed) event.

### Alarm Reset { #action-alarm-reset }

`inim_smartliving_alarm.alarm_reset`: resets the alarm and tamper memory of every area of the panel that has one and that your user code may operate. The other areas keep their memory, without an error.

| Field | Required | Type and values | Default | Example |
|---|---|---|---|---|
| target `entity_id` | yes | the panel's alarm panel entity | – | `alarm_control_panel.home` |
| `code` | no | the code of the [restricted users](#restricted-users-in-actions); needed only from them | – | `"4826"` |

Entities of other integrations in the target are skipped. If the panel's integration is not loaded, the action fails with a message.

### Re-read panel configuration { #action-reread-panel-configuration }

`inim_smartliving_alarm.reread_panel_configuration`: reads the panel configuration again and reloads the integration, like the button of the same name (see [Setup](setup.md#re-reading-the-panel-configuration)).

| Field | Required | Type and values | Default | Example |
|---|---|---|---|---|
| `config_entry_id` | yes | the panel | – | `01J…` |

```yaml
action: inim_smartliving_alarm.reread_panel_configuration
data:
  config_entry_id: your_config_entry_id
```

It fails, and keeps the stored configuration, when the panel cannot be reached, is in programming mode, or returns an incomplete configuration.

Only administrators can run this action or press the button of the same name: for any other user both are refused and nothing is read. Automations can always use them; a script uses them as the user who started it.

## Events { #events }

Automations can react to these events with an event trigger. They come from the integration's own commands; what the panel logs comes through the [event entities](entities.md#panel-events).

### Zones not ready { #event-zones-not-ready }

`inim_smartliving_alarm_zones_not_ready` fires each time an area is armed or a scenario is run with zones not ready, whether the command was refused, sent anyway or sent after bypassing them, and each time zones bypassed that way are [included again on disarm](#included-again-on-disarm).

| Field | Values |
|---|---|
| `config_entry_id` | the panel's configuration entry |
| `target` | the area's name, several area names separated by commas (from **Arm area**), or the scenario's name; for `reincluded`, the areas disarmed |
| `action` | `refused` (not sent), `armed_anyway` (sent with a warning), `refused_by_panel` (sent, and the panel refused it), `armed_with_bypass` (sent after bypassing zones), `reincluded` (zones bypassed to arm were included again on disarm) |
| `zones` | the zones not ready (for `reincluded`, the zones included again), each with `zone_id` (the number) and `zone_name` (the zone's name on the panel, for example `Kitchen window`, or `Zone 12` when it has none) |
| `bypassed` | the zones bypassed, as in `zones`, with `armed_with_bypass` (the delayed zones left as they are are in `zones` only); empty otherwise |
| `panel_refuses_not_ready` | `true` or `false`: whether the panel itself refuses arming with zones not ready; `null` before the configuration was read again by this version |

```yaml
triggers:
  - trigger: event
    event_type: inim_smartliving_alarm_zones_not_ready
```

### Scenario activation failed { #event-scenario-activation-failed }

`inim_smartliving_alarm_scenario_activation_failed` fires each time a scenario cannot be run: from the alarm panel, a scenario button or **Activate scenario**. A scenario refused because zones are not ready fires both events.

| Field | Values |
|---|---|
| `entity_unique_id` | the unique ID of the entity that ran it, or `<entry id>_activate_scenario_action` for the **Activate scenario** action |
| `entity_name` | the name of that entity, or the panel's entry title for the action |
| `action` | what was asked, in English, for example `arm away`, `activate scenario 'Night'` (the action) or `activate scenario 'Night' (index 1)` (a scenario button) |
| `scenario_index` | the scenario number minus 1 |
| `scenario_name` | the scenario's name |
| `reason` | `zones_blocked`, `no_areas_identified`, `unknown_zones_error`, `no_data_available`, `disarm_failed`, `panel_programming`, `command_failed`, `not_in_user_code` (not sent: the scenario changes none of your user code's areas), `unknown`, or the reason the panel gave (see below), except `open_zones` and `refused`, which give `zones_blocked` or `unknown_zones_error` |
| `panel_result` | the panel's reason when it refused the command (`open_zones` and `refused` included), `unknown` for a reason the integration does not know, or `null` when the panel did not refuse it |
| `blocking_zones` | the zones that stopped it, each with `zone_id`, `zone_name`, `status` (`not_ready`, `alarmed`, `short` or `tamper`) and `areas` (by name) |
| `message` | a description, always in English, whatever Home Assistant's language |

The panel's reasons are `invalid_code`, `open_zones`, `code_not_enabled`, `already_in_state`, `slot_out_of_range`, `slot_not_connected`, `null_terminal`, `cannot_be_bypassed`, `no_areas`, `double_zone_error`, `output_not_enabled`, `areas_armed` and `refused`; what each means is on [Troubleshooting](troubleshooting.md#when-the-panel-refuses-a-command).

### Wrong code { #event-wrong-code }

`inim_smartliving_alarm_wrong_code` fires for each wrong code a [restricted user](options.md#restricted-users) types or passes. The code is never in the event or the log.

| Field | Values |
|---|---|
| `config_entry_id` | the panel's configuration entry |
| `target` | what the command was for: areas, a scenario, the panel |
| `source` | `alarm_cards`, `action` or `alarm_panel` |
| `user_id` | the user's ID |
| `waiting` | `true` when this was the fifth wrong code in a row: that user's codes are refused for 60 seconds, and a notification says so |

## Switching outputs { #switching-outputs }

See [Outputs](entities.md#outputs).
