# Dashboard { #dashboard }

The integration comes with a dashboard that builds itself: the alarm panel, your scenarios, areas, zones, outputs and thermostats, and the panel's events, laid out from what you imported in the [options](options.md), with the integration's [alarm cards](alarm-cards.md). It follows the integration: import a zone or a scenario in the options and the dashboard shows it the next time it opens. There are no entity IDs to fill in and nothing else to install: the integration loads the dashboard itself.

![The dashboard on a computer](images/dashboard-desktop-light.webp#only-light){ width="800" }
![The dashboard on a computer](images/dashboard-desktop-dark.webp#only-dark){ width="800" }

## What it shows { #what-it-shows }

Each panel has its own view, in sections:

| Section | What it shows |
|---|---|
| At the top | the supply voltage, with its name |
| Panel | the [panel card](alarm-cards.md#panel-card), across the whole width: the panel's state, a button for each scenario marked *Active* or *Not ready*, the zones not ready, the faults, the bypassed zones, *Stop sirens and reset alarms* and *Clear call queue*, and *Custom scenario* |
| Areas | an [area card](alarm-cards.md#area-card) for each imported area: its state, its alarm, tamper and alarm memory while they are on, and a button for each mode |
| Zones | the imported zones grouped by area, in [zones cards](alarm-cards.md#zones-card), two columns wide on a large screen: each zone with its state, when it last changed, and its *Included* tick: untick it to bypass the zone, tick it to include it again |
| Outputs and climate | the imported outputs, switched with a tap (dimmers with a brightness slider), and the thermostats of the keypads you selected, with their temperature |
| Panel events | the [events card](alarm-cards.md#events-card), across the whole width: the [event log](entities.md#sensors) by day, 10 to a page, with filters, and every detail of an event when you select it |

Every arming, disarming and scenario asks first, and says which zones are not ready; see [Alarm cards](alarm-cards.md) for each card and for *Arm with bypass*. Sections with nothing to show are left out. Disabled entities are left out too, and entity IDs you renamed are followed. Scenarios, areas and zones are named as on the panel; one without a name there is shown by number, for example *Scenario 3* or *Area 3*. The output and thermostat cards show the entities' names as Home Assistant shows them elsewhere, without the panel's name in front (on versions before 2026.4, with it), and keep any name you gave an entity. The headings and the dashboard's own words are in English or Italian, following the language of your Home Assistant profile.

On a phone the sections are shown one below the other:

![The dashboard on a phone](images/dashboard-phone-light.webp#only-light){ width="300" }
![The dashboard on a phone](images/dashboard-phone-dark.webp#only-dark){ width="300" }

## Restricted users { #restricted-users }

For a user picked under [Restricted users](options.md#restricted-users), for example a wall tablet's, the dashboard leaves the outputs out; the thermostats stay, under *Climate*. The [alarm cards](alarm-cards.md#restricted-users) ask that user for the code. The dashboard has no area switch, arming mode select or scenario button, so nothing on it refuses. A section with thermostats and no outputs is headed *Climate* for everyone.

A dashboard you took control of keeps the cards it had, outputs included: for the tablet, use the dashboard as it comes. Other dashboards that a restricted user sees should hold no area switches, arming mode selects, scenario buttons or outputs.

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
