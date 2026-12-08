# Alarm cards { #alarm-cards }

The integration comes with four cards for your dashboards, for what Home Assistant's own cards can't do on this panel: every scenario with whether it can arm now, a mode for each area sent as one command, an *Included* tick on each zone, and the panel's events with every detail. The integration's [dashboard](dashboard.md) is built from them, and you can add them to any dashboard of your own. They are loaded by the integration itself: there is nothing else to install.

![The panel card](images/cards-panel-light.webp#only-light){ width="800" }
![The panel card](images/cards-panel-dark.webp#only-dark){ width="800" }

Every arming or disarming from the cards asks first, and the question says which zones are not ready (see [Asking first](#asking-first)). The cards follow your theme, light or dark, and the language of your Home Assistant profile, English or Italian.

## The panel card { #panel-card }

```yaml
type: custom:inim-smartliving-alarm-card
```

| Part | What it shows and does |
|---|---|
| At the top | the alarm panel's state, the active scenario and the areas armed |
| Scenarios | a button for each scenario your user code may run, in the panel's order, with what it does to each area. The active one is highlighted and marked *Active*; one that zones not ready would stop is marked *Not ready*, with the zones named. A button asks before it activates the scenario |
| Zones not ready | while an area is disarmed: the zones that would stop arming it away, with their areas; *Every zone is ready* otherwise |
| Faults | *No faults*, or each fault the panel reports |
| Bypassed zones | each zone bypassed, with *Include*; those Home Assistant bypassed to arm are marked *included again on disarm* (see [Included again on disarm](actions-events.md#included-again-on-disarm)) |
| Sirens and calls | *Stop sirens and reset alarms* and *Clear call queue*, which ask before they are sent (see [Sirens and calls](entities.md#sirens-and-calls)) |
| Custom scenario | folded at first: a mode for each area (*No change*, *Disarmed*, *Away*, *Partial*, *Instant*), sent together as one command with *Send to … areas*. The zones not ready for your choices are listed as you choose, each with its *Included* tick |

![Custom scenario](images/cards-custom-light.webp#only-light){ width="800" }
![Custom scenario](images/cards-custom-dark.webp#only-dark){ width="800" }

## The area card { #area-card }

```yaml
type: custom:inim-smartliving-area-card
area: 1
```

One area: its name and state, its *Alarm*, *Tamper* and *Alarm memory* marks while they are on, and a button for each mode, the current one highlighted. While the area is disarmed, the zones that would stop arming it away are named under the buttons.

![The area card](images/cards-area-light.webp#only-light){ width="400" }
![The area card](images/cards-area-dark.webp#only-dark){ width="400" }

## The zones card { #zones-card }

```yaml
type: custom:inim-smartliving-zones-card
area: 1
```

The zones of an area (or those you list with `zones`), each with its state and when it last changed, and an *Included* tick: untick it to bypass the zone, tick it to include it again. Open zones are in the warning colour, zones in tamper or with an alarm memory in the error colour. The tick is greyed out for a zone the panel may not bypass, and for one in none of your user code's areas. When the card is wide enough, the zones are in two columns, top to bottom and then on in the second column; on a phone or in a narrow section, in one.

![The zones card](images/cards-zones-light.webp#only-light){ width="800" }
![The zones card](images/cards-zones-dark.webp#only-dark){ width="800" }

## The events card { #events-card }

```yaml
type: custom:inim-smartliving-events-card
```

The [event log](entities.md#sensors) by day, newest first: time, event, where, who and how. The chips at the top show one group at a time (*Alarms*, *Tamper*, *Faults*, *Arming*, *Bypass*, *Access*); the card starts on *All* each time. Ended events are greyed out.

The events come in pages, 10 at a time by default: the arrows at the bottom move to older and newer events, next to which events are shown (*11–20 of 48*). Choose 10, 25, 50 or 100 under *Per page*: the choice is kept in this browser for this card, and doesn't change the dashboard. Choosing a group goes back to the newest page.

![The events card](images/cards-events-light.webp#only-light){ width="800" }
![The events card](images/cards-events-dark.webp#only-dark){ width="800" }

Select an event for every detail: the date and time to the second, its group, areas, zone, scenario, who (a user code or key), where (a keypad, a reader), how, and whether it started or ended. *Technical details* opens to show the event type, its code and the raw data; *Newer* and *Older* move through the events shown.

![An event's details](images/cards-event-details-light.webp#only-light){ width="500" }
![An event's details](images/cards-event-details-dark.webp#only-dark){ width="500" }

## Asking first { #asking-first }

Before a command is sent, the card asks, and asks the panel which zones are not ready for that exact command:

![The question before arming](images/cards-confirmation-light.webp#only-light){ width="500" }
![The question before arming](images/cards-confirmation-dark.webp#only-dark){ width="500" }

| What | The question | Buttons |
|---|---|---|
| Disarming | which areas, and their state now | *Cancel*, *Disarm* |
| Arming, every zone ready | which areas and in which mode, or what the scenario does | *Cancel*, *Arm* (or *Activate*, *Send*) |
| Arming, zones not ready | each zone with its area, its state and what *Arm with bypass* does to it | *Cancel*, *Arm anyway*, *Arm with bypass* |
| *Stop sirens and reset alarms*, *Clear call queue* | the button's question | *Cancel*, *Stop sirens* (or *Clear*) |

*   **Arm anyway** sends the command with the zones as they are (the `force` field of the actions). The panel can still refuse, if it is set not to allow arming with zones not ready.
*   **Arm with bypass** bypasses the zones not ready, then arms (see [Arm with bypass](actions-events.md#arm-with-bypass)): delayed, delayed viewable and route zones are left as they are, and Home Assistant includes the bypassed zones again when one of their areas is disarmed, wherever it is disarmed. It is greyed out, with the reason, when a zone can't be bypassed or is in none of your user code's areas, when only delayed zones are not ready, and when a delayed zone is in an area armed in **instant** mode: instant mode has no exit time, so that zone would stop the arming.

The command checks the zones again when it is sent. If the panel refuses, the card shows the panel's reason and keeps the question open.

## Restricted users { #restricted-users }

A user picked under [Restricted users](options.md#restricted-users) in the options, for example a wall tablet's, types a code in the question before disarming, *Stop sirens and reset alarms*, a scenario that switches an output, and, if you chose so, arming. A code of digits gets a keypad; any other, a password field. The buttons wait until something is typed.

*   **Bypassing a zone** whose area is armed asks too (*Bypass Front door?*), with the code. Including a zone, bypassing one in a disarmed area and *Clear call queue* ask nothing more.
*   **Wrong code**: the question stays open and says so. After five wrong codes in a row, that user waits a minute.
*   The code is sent to Home Assistant with the command, not kept by the card, and not in an action's data.

Other users see the cards as before.

For a dashboard of your own that a restricted user sees, keep area switches, arming mode selects, scenario buttons and outputs off it: they refuse for that user (outputs in both directions, because sirens are sometimes wired to outputs). Make a separate dashboard for the tablet's user, or show those cards only to other users with Home Assistant's visibility condition on the user. The [integration's dashboard](dashboard.md#restricted-users) does this by itself.

## Not ready: a prediction { #not-ready-a-prediction }

The *Not ready* marks, the zones not ready on the panel and area cards and the live list of *Custom scenario* are worked out by Home Assistant from the states it already reads: they cost the panel no reads, and follow the zones as they open and close. They are a prediction of the panel's own answer. The question before a command asks the panel itself; where the two differ, the question shows the panel's answer.

## Options { #options }

| Option | Cards | Required | What it does |
|---|---|---|---|
| `entry_id` | all | with several panels | the panel, by its configuration entry |
| `device_id` | all | with several panels, instead of `entry_id` | the panel, by its device |
| `area` | area, zones | area card; zones card without `zones` | the area's number |
| `zones` | zones | without `area` | the zones' numbers, for example `[1, 2, 54]` |
| `title` | zones | no | the card's title; the area's name by default |
| `entity` | events | no | another event log sensor |
| `page_size` | events | no | events per page until one is chosen under *Per page*: 10 (the default), 25, 50 or 100 |

The card editor offers the panel (with several panels), the area and the events per page; the other options are set in YAML.

## On a phone { #on-a-phone }

The cards fit the width of a phone: the events take two lines each, and questions and event details fill the screen.

![The question on a phone](images/cards-phone-light.webp#only-light){ width="300" }
![The question on a phone](images/cards-phone-dark.webp#only-dark){ width="300" }
