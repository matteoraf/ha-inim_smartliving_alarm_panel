# Dashboard { #dashboard }

The integration comes with a dashboard that builds itself: the alarm panel, your scenarios, areas, zones, outputs and thermostats, and the panel's events, laid out from what you imported in the [options](options.md). It follows the integration: import a zone or a scenario in the options and the dashboard shows it the next time it opens. There are no entity IDs to fill in and nothing else to install: the integration loads the dashboard itself.

![The dashboard on a computer](images/dashboard-desktop-light.webp#only-light){ width="800" }
![The dashboard on a computer](images/dashboard-desktop-dark.webp#only-dark){ width="800" }

## What it shows { #what-it-shows }

Each panel has its own view, in sections:

| Section | What it shows |
|---|---|
| At the top | the active scenario and the supply voltage, with their names; *No faults* in green, or *Fault* in red while the panel reports a fault |
| Panel | the alarm panel card, with a button for each mode you mapped to a scenario in the options; *Stop sirens and reset alarms* and *Clear call queue*, which ask before they are sent (see [Sirens and calls](entities.md#sirens-and-calls)) |
| Scenarios | a button for each imported scenario that has one, two per row, lit while the scenario is the active one; it asks before it activates the scenario (see [Scenarios](entities.md#scenarios)) |
| Areas | each imported area with its arming mode under its name, and a button for each mode; from Home Assistant 2026.10 the current mode's button is highlighted. The area's alarm, tamper and alarm memory sensors are next to its name while they are on |
| Zones | the imported zones grouped by area, each with its state and, next to it, its *Included* switch: tap it to bypass the zone, and again to include it |
| Outputs and climate | the imported outputs, switched with a tap (dimmers with a brightness slider), and the thermostats of the keypads you selected, with their temperature |
| Faults | only while the panel reports a fault: *Fault* and each fault that is on |
| Panel events | the [event log](entities.md#sensors) by day: time, event, where, who and how |

Sections with nothing to show are left out. Disabled entities are left out too, and entity IDs you renamed are followed. Scenarios and areas are named as on the panel; one without a name there is shown by number, for example *Scenario 3* or *Area 3*. The other cards show the entities' names as Home Assistant shows them elsewhere, without the panel's name in front (on versions before 2026.4, with it), and keep any name you gave an entity. The headings and the dashboard's own words are in English or Italian, following the language of your Home Assistant profile.

On a phone the sections are shown one below the other:

![The dashboard on a phone](images/dashboard-phone-light.webp#only-light){ width="300" }
![The dashboard on a phone](images/dashboard-phone-dark.webp#only-dark){ width="300" }

## Adding the dashboard { #adding-the-dashboard }

=== "Home Assistant 2026.5 and later"

    1.  Go to **Settings** → **Dashboards** and select **Add dashboard**.
    2.  Under **Community dashboards**, pick **Inim SmartLiving**.
    3.  Keep or change the title and the icon, and select **Create**.

=== "Earlier versions"

    1.  Go to **Settings** → **Dashboards**, select **Add dashboard**, then **New dashboard from scratch**. Give it a title and select **Create**.
    2.  Open the new dashboard, select **Edit dashboard** (the pencil), then **Raw configuration editor** in the menu (⋮).
    3.  Replace everything with these lines and save:

        ```yaml
        strategy:
          type: custom:inim-smartliving
        ```

If **Inim SmartLiving** is not listed right after you added the integration, refresh the page in your browser: the browser gets the dashboard when it loads Home Assistant. If the dashboard says it timed out waiting for the strategy, reload the page too: see [The dashboard did not load](troubleshooting.md#the-dashboard-did-not-load).

The dashboard is in the sidebar, for every user of Home Assistant.

## Several panels { #several-panels }

With several panels, the dashboard has a view for each, in tabs named after the panels. To show one panel only, open the dashboard, select **Edit dashboard** (the pencil), choose the panel under **Panel** and save. Add one dashboard for each panel this way to give each its own place in the sidebar.

In the raw configuration editor the panel is the `entry_id` line, the ID of the panel's configuration entry:

```yaml
strategy:
  type: custom:inim-smartliving
  entry_id: your_config_entry_id
```

## Changing the layout { #changing-the-layout }

The dashboard is built again each time it opens, so its cards cannot be edited as they are. To change them, select **Edit dashboard** (the pencil), then **Take control** in the menu (⋮): Home Assistant turns it into an ordinary dashboard with the same cards, which you can then change as you like.

!!! warning "A dashboard you took control of no longer follows the options"

    Items you import later are not added, and the cards of items you remove show that their entity is not found. To start again from the current options, delete that dashboard and add the Inim SmartLiving dashboard again.
