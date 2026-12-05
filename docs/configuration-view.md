# Configuration view { #configuration-view }

The **Inim SmartLiving** page in the sidebar shows your panel's programming at a glance: its areas, zones, scenarios, outputs and devices, as the integration read them from the panel, together with what the integration knows about them. It only shows: nothing can be changed on it, and nothing is read from the panel when you open it.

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

An area, zone or scenario is *in use* when the panel's programming uses it (a zone in an area, an area with such a zone, a scenario that changes an area) or when you imported it. The Zones tab can show the zones of one area only: pick it above the table.

![The Zones tab, with a zone opened](images/config-view-zones-light.webp#only-light){ width="800" }
![The Zones tab, with a zone opened](images/config-view-zones-dark.webp#only-dark){ width="800" }

Rows with an entity have a link at the end: it opens the entity's dialog, as on a dashboard. The *Now* column of the Zones tab follows the zones' states; everything else is the programming as read.

## After a change on the panel { #after-a-change-on-the-panel }

The page shows the programming as the integration last read it. After a change on the panel (from a keypad or the installer software), read the configuration again with **Re-read panel configuration** (see [Re-reading the panel configuration](setup.md#re-reading-the-panel-configuration)), then open the page again. The integration's own check tells you when the programming has changed, with a repair.

A value shown as *Not known* is one the stored configuration does not have, for example after an update from an earlier version: reading the configuration again fills it in.

## Several panels { #several-panels }

With several panels, pick one in the list at the top of the page.

## What it does not show { #what-it-does-not-show }

*   **Other user codes**: the integration reads only the user code of its PIN.
*   **The keypads' areas and the timers' programs**: the integration does not read them.
*   **The event log**: it is on the [dashboard](dashboard.md) and in the [event log sensor](entities.md#sensors).
*   **Phone numbers**: only their names, as the integration reads them.
