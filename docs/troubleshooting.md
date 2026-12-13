# Troubleshooting { #troubleshooting }

Start with the table: find your problem, then follow the link for the details.

| Problem | What to check |
|---|---|
| The setup is refused | The message on the form: see [Why the setup can be refused](setup.md#why-the-setup-can-be-refused). |
| Home Assistant cannot connect | Address, port, network, firewall: see [Cannot connect](#cannot-connect). |
| **Search the network** finds no board | Same subnet, free UDP ports: see [Search finds no board](#search-finds-no-board). |
| A command fails with a message | The message says why: see [When the panel refuses a command](#when-the-panel-refuses-a-command). |
| A command is refused with *Not allowed for restricted users* | The user is a restricted user: see [Restricted users](options.md#restricted-users). |
| A restricted user forgot the code, or typed too many wrong codes | See [Forgot the code](#forgot-the-code) and [Too many wrong codes](#too-many-wrong-codes). |
| Arming is refused because zones are not ready | Close or bypass the zones, or arm anyway: see [Zones not ready](actions-events.md#zones-not-ready). |
| Commands fail with "the panel is in programming mode" | Wait until programming has ended: see [Programming mode](#programming-mode). |
| Names, zones or scenarios are out of date | Use **Re-read panel configuration**: see [Setup](setup.md#re-reading-the-panel-configuration). |
| A repair is listed: the panel's programming has changed, its clock is off, zones are still bypassed, a restricted user was removed | See [Repairs](#repairs). |
| Home Assistant asks for the PIN, or for a SmartLAN/G board's user name and password | See [When the PIN is no longer accepted](setup.md#reauthentication). |
| Entities are missing, too many, or not updating | See [Entities missing or not updating](#entities-missing-or-not-updating). |
| The Inim app or the installer software cannot connect locally | Turn on slow polling mode: see [The Inim app](#the-inim-app-cannot-connect-locally). |
| Entities unavailable for a while after the panel's programming was changed | See [After the panel's programming was changed](#after-the-panels-programming-was-changed). |
| The dashboard says *Timeout waiting for strategy element … to be registered* | Reload the page: see [The dashboard did not load](#the-dashboard-did-not-load). |
| Reporting a problem | Attach a [system report](system-report.md) to the GitHub issue, and if you can a [debug log](#debug-log). |

## When the panel refuses a command { #when-the-panel-refuses-a-command }

Arming, disarming, bypassing a zone, running a scenario, resetting the alarm memory, switching an output and changing a thermostat fail with a message when they are not carried out. The message says which of three things happened.

**1. The integration did not send the command.**

*   Before arming or running a scenario, the integration checks the zones (see [Zones not ready](actions-events.md#zones-not-ready)). If some are not ready and the option says *Refuse*, the message lists them and nothing is sent to the panel.
*   Your user code may not operate the area, zone or scenario (*"User code 2 - Anna may not operate Garage, so nothing was sent."*): the panel would refuse the command, so it is not sent. Use a PIN whose user code has that area on the panel, or see [Items outside your user code](entities.md#items-outside-your-user-code).
*   While the panel is in programming mode, it ignores commands, so none is sent (*"The command for Area 3 was not sent: the panel is in programming mode. Try again when programming has ended."*). If the panel enters programming mode while a command is being sent, the message says that the command may not have been carried out: check the area or zone, and try again when programming has ended.

**2. The panel refused it.** The message gives the panel's reason:

| Message | Reason in events | What to do |
|---|---|---|
| The panel did not accept the PIN | `invalid_code` | The user code was changed or deleted on the panel: enter the current PIN when Home Assistant asks for it (see [When the PIN is no longer accepted](setup.md#reauthentication)), or with **Reconfigure**. |
| The PIN is not enabled for it | `code_not_enabled` | The user code does not control that area: enable it on the panel or use another code. |
| It does not allow arming while zones are not ready | `open_zones` | Close or bypass the open zones of the area, then arm again. |
| The zone cannot be bypassed | `cannot_be_bypassed` | The zone's programming on the panel does not allow it. |
| None of the zone's areas is in the user code | `no_areas` | The zone belongs to no area, or to none of your user code's areas: add one of them to the code on the panel, or use another code. |
| Double zone error | `double_zone_error` | The zone's programming on the panel does not allow it. |
| It is already in the requested state | `already_in_state` | Nothing to do: the zone or area was already as requested. |
| Its terminal is out of range | `slot_out_of_range` | The zone's or output's terminal has changed on the panel: use **Re-read panel configuration**. |
| Its terminal is not connected | `slot_not_connected` | As above. |
| Its terminal is not in use | `null_terminal` | As above. |
| The output is not enabled | `output_not_enabled` | Your user code may not switch that output: enable it for the code on the panel, or untick the output. |
| The output is locked while its areas are armed | `areas_armed` | The panel does not let the output change while its areas are armed: disarm them first. |
| The panel refused the command | `refused` | The panel gave no reason. |
| The panel refused the command (result code N) | `unknown` | The panel gave a reason the integration does not know yet. |

**3. The command could not be completed.** The panel could not be reached, or its answer could not be read. See [Cannot connect](#cannot-connect); try again once the connection is back.

A failed scenario also shows a notification and fires the [`inim_smartliving_alarm_scenario_activation_failed`](actions-events.md#event-scenario-activation-failed) event, with the reason.

## Repairs { #repairs }

Some conditions need you to act. Home Assistant lists them in **Settings** → **System** → **Repairs**, each with your panel's name; some can be fixed from there with **Submit**. A PIN that the panel no longer accepts is asked for in its own way: see [When the PIN is no longer accepted](setup.md#reauthentication).

### The panel's programming has changed { #repair-configuration-changed }

The panel's programming differs from the configuration Home Assistant read earlier: the repair lists what differs (names, zones, scenarios, areas, outputs, the user code's permissions, enabled devices, general options or firmware). If the PIN no longer matches any user code, Home Assistant asks for the current one instead (see [When the PIN is no longer accepted](setup.md#reauthentication)). Until it is read again, names, zones, scenarios and outputs in Home Assistant may be out of date.

The integration checks this by itself when it starts (unless it has just read the configuration), once a week, after programming mode ends and after the panel did not answer for a while (the panel restarts after a change made with the installer software). The check runs about a minute and a half later, reads the configuration as **Re-read panel configuration** does (about 50 requests, a couple of seconds on SmartLAN/SI) and writes nothing to the panel. While the entry's **Enable polling for changes** system option is off, it does not run when the integration starts or weekly.

*   **What to do:** open the repair and click **Submit**. Home Assistant reads the configuration again and reloads the integration, as **Re-read panel configuration** does (see [Re-reading the panel configuration](setup.md#re-reading-the-panel-configuration)): your options and entity IDs stay as they are, and areas, zones and scenarios added on the panel are listed, unticked, in the options.
*   **When it goes away:** once the configuration is read again (from the repair, the button or the action, **Reconfigure**, or when Home Assistant asks for the PIN), or when a later check finds no difference. It stays after a restart until then.

### The panel's clock is behind or ahead { #repair-panel-clock }

The panel stamps its events with its own clock. From the times of the events it logs while Home Assistant reads it, the integration works out how far the panel's clock is from Home Assistant's, without reading anything more from the panel. The repair shows when the clock is at least 5 minutes off on two events in a row.

*   **Why it matters:** the panel runs its timers, timed scenarios and thermostat programs on its own clock, and its event log shows its times.
*   **What to do:** set the panel's date and time from a keypad (in the user menu, if your code is allowed to) or ask your installer. A difference of about a whole hour is usually the panel's automatic daylight saving option or Home Assistant's time zone (**Settings** → **System** → **General**): check both. Home Assistant does not set the panel's clock.
*   **When it goes away:** by itself, once the panel logs an event within 2 minutes of Home Assistant's time; setting the clock logs one. It stays after a restart until then.

### Entities that are no longer updated { #repair-leftover-entities }

Versions before 0.4 created zone entities for terminals that are not zones on the panel (unused or output terminals). Scenario buttons and outputs are no longer created once your user code may not use them: a scenario that changes areas, none of them the code's, or an output the code may no longer switch. These entities are no longer updated. Open the repair and click **Submit** to remove them from Home Assistant: the repair lists them first. Automations, scripts and dashboards that use them will no longer find them. Nothing is sent to the panel. You can also delete them yourself in **Settings** → **Devices & services** → **Entities**; the repair goes away when none is left.

### Zones still bypassed after disarming { #repair-zones-still-bypassed }

Zones bypassed by [*Arm with bypass*](actions-events.md#arm-with-bypass) are included again when one of their areas is disarmed. When the panel refuses that (for example because the user code of your PIN has changed), the zones stay bypassed and the repair lists them.

*   **What to do:** include them with their bypass switches (*Zone N included*), or from a keypad.
*   **When it goes away:** once they are included, whoever includes them. Home Assistant also tries again the next time one of their areas is disarmed.

### A restricted user was removed { #repair-restricted-user-removed }

A user listed under [Restricted users](options.md#restricted-users) no longer exists. A user removed and created again is a new user, so the tablet would no longer be restricted.

*   **What to do:** open the integration's options, choose **Restricted users**, pick the users again and save.
*   **When it goes away:** once the options are saved; the users that no longer exist are dropped.

### Panel not supported { #repair-unsupported-panel }

A panel without a memory layout of its own (firmware 5.0x, another model) that was set up with an earlier version keeps running with the SmartLiving 1050's layout: see [Known limitations](limitations.md#known-limitations). Please report it on GitHub with the model and firmware.

??? note "Installer access left enabled"

    There is no repair for it: many users keep it enabled so that the installer can service the panel. The *Installer enabled* sensor shows it, and an automation can remind you, for example after a day:

    ```yaml
    triggers:
      - trigger: state
        entity_id: binary_sensor.home_installer_enabled
        to: "on"
        for: "24:00:00"
    actions:
      - action: persistent_notification.create
        data:
          message: "The installer code is still allowed on the panel."
    ```

## Common problems { #common-problems }

### Cannot connect { #cannot-connect }

*   Verify the IP address and port of your SmartLAN board.
*   Make sure Home Assistant can reach the board's address on that port (check firewalls and network segmentation).
*   Make sure the board is powered and connected to the network.
*   If the board's address or port has changed, update it with **Reconfigure** (see [Changing the connection details](setup.md#changing-the-connection-details-reconfigure)) instead of removing the integration.
*   If a SmartLAN/G board's user name or password has changed, Home Assistant asks for the current ones (see [When the PIN is no longer accepted](setup.md#reauthentication)); you can also enter them with **Reconfigure** (see [Changing the connection details](setup.md#changing-the-connection-details-reconfigure)).
*   **Panel away for a long time:** Home Assistant shows the entities as unavailable and keeps trying; there is no repair for it, as it usually ends by itself (power, network, another app on the board). If the board got a new address, enter it with **Reconfigure**; **Search the network**, when you add a panel, shows the boards on Home Assistant's subnet with their addresses.

### Search finds no board { #search-finds-no-board }

*   The search only reaches boards on the same subnet as Home Assistant (the boards answer only on their own network segment). Enter a board on another subnet or VLAN by hand.
*   The search listens on UDP ports 5001 (SmartLAN/SI) and 7001 (SmartLAN/G) of the Home Assistant host; another program using them, or a firewall, prevents it.
*   Boards that are already set up are not listed.

### SmartLAN/G: the reply was not in the expected format { #smartlang-the-reply-was-not-in-the-expected-format }

The setup says *"The SmartLAN/G board answered, but its reply was not in the expected format"*. Check the board's user name and password first. If they are right, your board probably answers in a way this integration does not handle yet. Please open a GitHub issue with your panel model and firmware, the board's version and a [debug log](#debug-log) of a setup attempt.

### The Inim app cannot connect locally { #the-inim-app-cannot-connect-locally }

The SmartLAN/SI board accepts only one local connection at a time. While Home Assistant reads the panel at the [Polling](options.md#polling) intervals, it keeps its connection to the board open, so the app cannot connect locally meanwhile. Remote access through Inim Cloud is not affected.

Turn on **Slow polling mode** on the panel's device page (see [Slow polling mode](options.md#slow-polling-mode)). Home Assistant then reads the panel every 30 seconds by default (**Reading interval in slow polling mode**, in [Polling](options.md#polling)) and closes its connection after each read, so the app, or the installer software, can connect in between. While another app is connected, the entities are unavailable; while the installer software reads the panel's programming, that can last about a minute. If the installer software reports a connection error, try again: Home Assistant's read may have taken the board for a moment. The mode turns itself off after 60 minutes, unless you set it otherwise.

### Programming mode { #programming-mode }

*   Someone is programming the panel from a keypad, or the panel is reloading its configuration. Commands work again when programming has ended; the *Programming mode* sensor shows when.
*   Programming from the installer software on a PC does not block commands. To connect the installer software over your network, turn on [slow polling mode](options.md#slow-polling-mode) first.

### The dashboard did not load { #the-dashboard-did-not-load }

The dashboard shows *Error loading the dashboard strategy: Error: Timeout waiting for strategy element ll-strategy-dashboard-inim-smartliving to be registered*. The page was opened while Home Assistant was still starting, before the integration was set up, so the browser did not get the dashboard. Reload the page once Home Assistant has started. A wall tablet or the companion app can reload the page by itself during a restart and then show this message: reload it again after the restart.

### After the panel's programming was changed { #after-the-panels-programming-was-changed }

After a change to its programming, made with the installer software or from a keypad, the panel may stop answering for a short while. Home Assistant shows the entities as unavailable meanwhile, and as usual again once the panel answers. When the panel did not answer for a while, the log says for how long.

The integration then checks whether the panel's programming still matches the configuration it read, and a repair tells what changed (see [The panel's programming has changed](#repair-configuration-changed)). To pick up new names, zones or scenarios at once, use **Re-read panel configuration** (see [Setup](setup.md#re-reading-the-panel-configuration)).

### Commands not carried out { #commands-not-carried-out }

*   The error message tells why (see [When the panel refuses a command](#when-the-panel-refuses-a-command)).
*   Check that the PIN is a valid user PIN of the panel, with the areas you want to control. A user code tied to a timer works only while that timer is on: the `timer` attribute of the *User code* sensor names it, and the log says so when the panel refuses a command for such a code. Setup and **Reconfigure** refuse a PIN that matches no user code. When the stored PIN no longer matches one, Home Assistant asks for the current PIN (see [When the PIN is no longer accepted](setup.md#reauthentication)); you can also change it with **Reconfigure** (see [Changing the connection details](setup.md#changing-the-connection-details-reconfigure)).
*   **Arming is refused because zones are not ready**: close or bypass the zones the message lists, or set **When zones are not ready** to *Arm anyway and warn* (or use `force: true` in an action). See [Zones not ready](actions-events.md#zones-not-ready).

### Restricted users: forgot the code { #forgot-the-code }

The code cannot be read back, only replaced: an administrator opens the integration's options, chooses **Restricted users**, and types a new code twice.

### Too many wrong codes { #too-many-wrong-codes }

After five wrong codes in a row, a [restricted user](options.md#restricted-users)'s codes are refused for 60 seconds, the right one too (*Too many wrong codes*), and a notification says so. Each further wrong code starts another minute; a right code starts the count again. Other users are not affected. A restart of Home Assistant or a reload of the integration clears the count.

### Entities briefly unavailable { #entities-briefly-unavailable }

Now and then a SmartLAN board reads a request and never answers it, while a new connection is answered at once. The integration waits 3 seconds for the reply to a read, then sends the read once more on a new connection. That read then comes about 3 to 4 seconds late, and the entities stay available; nothing is logged above debug level. In a [debug log](#debug-log), each such read shows as *No reply within 3 s; repeating the read on a new connection*, and the [system report](system-report.md) counts them in its connection statistics (`reads_repeated_after_timeout`).

The entities are still shown as unavailable when the repeated read gets no reply either, or when no connection can be opened: the board is then out of reach, and the log says so as usual (see [Cannot connect](#cannot-connect)). A command is never sent twice: when its acknowledgement does not come within 5 seconds, it is reported as failed, and the next read shows whether the panel carried it out. The [system report](system-report.md) (**Download diagnostics**) shows how often and for how long the entities were unavailable since the integration was loaded, and which read failed: attach it to your report if this happens often.

### Entities missing or not updating { #entities-missing-or-not-updating }

*   Check the Home Assistant logs (**Settings** → **System** → **Logs**) for errors from the `inim_smartliving_alarm` integration.
*   Check the intervals in the [Polling](options.md#polling) options. Too short can keep the board busy; too long delays updates. The log says when the panel cannot keep up with them.
*   Only ticked items get entities: check the options under **Areas, zones, scenarios, outputs and thermostats**.
*   A zone is listed only if its terminal is programmed as a zone on the panel. If you changed the panel's programming, use **Re-read panel configuration** first.

??? note "Rare cases: no switches, no scenario buttons"

    The area, zone and output switches are created only when the panel data stored for the areas has names, and the scenario buttons only when the scenarios have names. If they are all missing, use **Re-read panel configuration**; the log says when the names are missing.

### Debug log { #debug-log }

To get a debug log, add this to `configuration.yaml`, restart Home Assistant and repeat what failed:

```yaml
logger:
  logs:
    custom_components.inim_smartliving_alarm: debug
```

The log shows the requests and replies; the PIN is masked, and the board's user name and password are never logged. Remove the lines again afterwards.
