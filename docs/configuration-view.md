# Configuration view { #configuration-view }

The **Inim SmartLiving** page in the sidebar shows your panel's programming at a glance: its areas, zones, scenarios, outputs and devices, as the integration read them from the panel, together with what the integration knows about them. It only shows: nothing can be changed on it, and nothing is read from the panel when you open it. Your codes and other [private data](#private-data) are on a tab of their own, read from the panel only when you ask.

![The Overview tab of the configuration view](images/config-view-overview-light.webp#only-light){ width="800" }
![The Overview tab of the configuration view](images/config-view-overview-dark.webp#only-dark){ width="800" }

The page is in the sidebar for Home Assistant's administrators only, while at least one panel is set up. Its words follow the language of your Home Assistant profile (English or Italian); areas, zones and the other items are named as on the panel, and one without a name there is shown by number, for example *Zone 3*.

## What it shows { #what-it-shows }

| Tab | What it shows |
|---|---|
| Overview | the panel: model, firmware, board, how many areas, zones, scenarios and outputs are in use on the panel and how many you imported, the size of the event log; your user code (the one of the PIN): its number, name, type, areas, outputs, timer and options; the panel's general options; the integration: the last [configuration check](setup.md#re-reading-the-panel-configuration) and the next one, the panel clock, the polling intervals and the open repairs |
| Areas | each area in use: its zones, exit and entry times, entry time 2, pre-arm warning, patrol time, timer and options |
| Zones | each zone in use: its area, type, balancing, sensor, where it is wired (the panel board, an expander or a keypad) and its state now. Select a zone for the rest: alarm cycles, alarm pulse or shock sensitivity, pulses, its bypass switch (or why it has none), how Home Assistant shows it, its terminal, whether it is imported and its options |
| Scenarios | each scenario in use: what it does to each area, the output it switches on, its button in Home Assistant and the alarm panel modes mapped to it in the [options](options.md) |
| Outputs | the terminal outputs and O1-O3: their kind (on/off, monostable with its time, dimmer), whether the installer marked them as home automation outputs, their options, and whether your user code may switch them |
| Devices | the keypads (and whether their thermostat is imported), readers, expanders (with their zones and outputs) and sirens enabled on the panel; the keys, timers (with the areas they arm and disarm) and phone numbers that have a name, phone numbers by name only; whether a GSM or power supply module is enrolled |
| Private data | the PINs, the installer code, the phone numbers, the key serials and the board's network details and passwords, once you select **Show** (see [Private data](#private-data)) |

An area, zone or scenario is *in use* when the panel's programming uses it (a zone in an area, an area with such a zone, a scenario that changes an area) or when you imported it. The Zones tab can show the zones of one area only: pick it above the table.

![The Zones tab, with a zone opened](images/config-view-zones-light.webp#only-light){ width="800" }
![The Zones tab, with a zone opened](images/config-view-zones-dark.webp#only-dark){ width="800" }

Rows with an entity have a link at the end: it opens the entity's dialog, as on a dashboard. The *Now* column of the Zones tab follows the zones' states; everything else is the programming as read.

## Private data { #private-data }

The **Private data** tab is empty until you select **Show**: the integration then reads the data from the panel, which takes a few seconds. The tab shows:

*   **User codes**: the name and PIN of each user code that has a PIN, with a mark on the one Home Assistant uses.
*   **Installer code**: see [Finding the installer code](#finding-the-installer-code).
*   **Phone numbers**: the numbers programmed on the panel, with their names.
*   **Keys**: each key's serial number, as the installer software shows it, for example to find a lost key on the panel.
*   **Panel and board**: the panel's serial number (firmware 6) and what the SmartLAN board says about itself. A SmartLAN/SI board gives its MAC address, network settings, firmware, dynamic DNS account and LAN password, unless another app is using it at that moment. A SmartLAN/G board gives only its port and firmware, and only when Home Assistant is on the same network as the board.

What your panel or board does not give is shown as *Not available*: the installer code, the phone numbers and the key serials need panel firmware 5.1 or newer.

The data is cleared when you select **Hide**, open another tab, pick another panel or leave the page. Home Assistant does not store it, and the integration does not write it to the log.

!!! note "When the data cannot be read"

    The tab says why, and you can try again:

    *   the panel is in programming mode, or did not answer;
    *   Home Assistant's own debug log is on. It records every message sent to the browser, so the data would end up in the log. This happens with `default: debug` under `logger:`, or with `homeassistant.components.websocket_api` at `debug`; the integration's own [debug log](troubleshooting.md#debug-log) is not a problem.

### Finding the installer code { #finding-the-installer-code }

If you don't have your panel's installer code, the page shows it (panel firmware 5.1 or newer):

1.  As an administrator, open **Inim SmartLiving** in the sidebar and select the **Private data** tab.
2.  Select **Show**. The code is under *Installer code*.

## Downloading the page { #downloading-the-page }

**Download**, at the top of the page, saves the panel's page as a JSON file: all the tabs, in a file named after the panel and the date.

The private data is in the file only if it is on screen when you select **Download**. From any other tab, or before you select **Show**, the file holds no PIN, phone number, key serial or password.

!!! warning "Keep the file private"

    A file saved while the private data is shown holds every PIN of your panel: do not share it, and delete it when you no longer need it. To report a problem, attach a [system report](system-report.md) instead.

## After a change on the panel { #after-a-change-on-the-panel }

The page shows the programming as the integration last read it. After a change on the panel (from a keypad or the installer software), read the configuration again with **Re-read panel configuration** (see [Re-reading the panel configuration](setup.md#re-reading-the-panel-configuration)), then open the page again. The integration's own check tells you when the programming has changed, with a repair.

A value shown as *Not known* is one the stored configuration does not have, for example after an update from an earlier version: reading the configuration again fills it in.

## Several panels { #several-panels }

With several panels, pick one in the list at the top of the page.

## What it does not show { #what-it-does-not-show }

*   **The keypads' areas and the timers' programs**: the integration does not read them.
*   **The event log**: it is on the [dashboard](dashboard.md) and in the [event log sensor](entities.md#sensors).
