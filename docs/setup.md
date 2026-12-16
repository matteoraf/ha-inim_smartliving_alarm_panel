# Setup { #setup }

This page shows how to add your panel to Home Assistant, how to change its connection details later, how to read its configuration again after a change on the panel, and how to remove it.

## Adding a panel { #adding-a-panel }

After [installing](installation.md#installing) the integration and restarting Home Assistant:

1.  Go to **Settings** → **Devices & services**.
2.  Click **Add integration**, search for **Inim SmartLiving Alarm** and select it.
3.  Choose how to find the panel:

    ![Choosing the connection type](images/setup-connection-type.webp){ width="480" }

    *   **Search the network** lists the SmartLAN boards that answer and are not set up yet. Pick yours, and its address and port are filled in for you. The search only finds boards on the **same subnet as Home Assistant**.
    *   **SmartLAN/SI board** or **SmartLAN/G board**: enter the details yourself. Use these when the search does not find your board.

4.  Enter the board's address, the port and your PIN, and give the panel a name. The fields are described [below](#connection-fields).

    ![The SmartLAN/SI connection form](images/setup-connection.webp){ width="480" }

5.  Click **Submit**. The integration connects to the panel, checks it and reads its configuration. If the setup is refused, the message says why (see [below](#why-the-setup-can-be-refused)).
6.  Choose the **areas, zones, scenarios, outputs and thermostats** to import. Each one you tick gets its entities. What the panel shows in use is already ticked; change it if you like.

    ![Choosing the areas, zones, scenarios, outputs and thermostats](images/setup-items.webp){ width="560" }

7.  Set the **Initial options**: how many events to keep and which scenarios the alarm panel card uses. See [Options](options.md#initial-options).

    ![The initial options](images/setup-initial-options.webp){ width="480" }

8.  Click **Submit**. The panel appears as a device with its entities: see [Entities](entities.md).

### Connection fields { #connection-fields }

| Field | Needed for | What to enter |
|---|---|---|
| **Host** | both boards | The board's IP address, for example `192.168.1.100`. |
| **Port** | both boards | The board's TCP port: 5004 unless it was changed in the board's settings. |
| **Board user name** and **Board password** | SmartLAN/G only | The user name and password of the board's web page. The board encrypts the connection with them. |
| **PIN code** | both boards | A user PIN of the panel, 1 to 6 digits. Commands are sent with it, so it needs the areas you want to control. |
| **Panel name** | optional | The name of the panel in Home Assistant, for example `Home`. Entity IDs start with it. |

### What the items step lists { #what-the-items-step-lists }

??? note "Areas, zones, scenarios, outputs and devices"

    *   **Areas**: every area of the panel (5 on a SmartLiving 505 or 515, 10 on a 1050, 15 on a 10100).
    *   **Zones**: the zones of the panel. Only terminals programmed as zones are listed (outputs and unused terminals are not), including the second zones of double terminals (11 to 20 on the 505, 21 to 40 on the 515, 51 to 100 on the 1050, 101 to 200 on the 10100).
    *   **Scenarios**: every scenario of the panel (30).
    *   **Outputs**: the outputs your user code may switch, with their kind (on/off, monostable with its time, or dimmer); the section is shown only if there are some. **Only the outputs the installer marked as home automation outputs are ticked** (firmware 6): an output can drive a siren, a lock or a gate, so tick only the ones you mean to switch from Home Assistant (see [Outputs](entities.md#outputs)).
    *   **Found on the panel**: the keypads, readers, expanders and sirens enabled on the panel, by name, for reference.

    The setup ticks what the panel shows in use and your user code may operate: the zones that belong to one of its areas, those areas, the scenarios that change at least one of them, and the outputs the installer marked as home automation outputs. The step names the areas of your user code. Areas, zones and scenarios outside it stay listed: ticked, areas and zones get their sensors, but their switches refuse; a scenario that changes none of its areas gets no button (see [Items outside your user code](entities.md#items-outside-your-user-code)). Each section can be folded.

### Why the setup can be refused { #why-the-setup-can-be-refused }

| Message | What to do |
|---|---|
| Failed to connect. Please check the Host and Port … | Check the address and port, that Home Assistant can reach the board, and that no other program is connected to it (see [Troubleshooting](troubleshooting.md#common-problems)). |
| The PIN must be 1 to 6 digits. | Enter the PIN as digits only. |
| The PIN does not match any user code of the panel. | Enter the PIN of a user code programmed on the panel. |
| The SmartLAN/G board did not accept the connection. | Check the board's user name and password. |
| The SmartLAN/G board answered, but its reply was not in the expected format. | If the user name and password are right, your board may answer in a way the integration does not handle yet: see [Troubleshooting](troubleshooting.md#common-problems). |
| The panel is in programming mode … | Try again when programming has ended. |
| The panel's firmware is not supported: firmware 5.1 or newer is needed. | Firmware older than 5.1 cannot be set up. |
| This SmartLiving model is not supported yet. | Please report the model and firmware on GitHub. |
| This Inim Alarm panel is already configured. | The panel is already set up in Home Assistant. |

## Changing the connection details (Reconfigure) { #changing-the-connection-details-reconfigure }

If the address, port or PIN of your panel change (or, for SmartLAN/G, the board's user name or password), you do not need to remove and add the integration again:

1.  Go to **Settings** → **Devices & services** and open **Inim SmartLiving Alarm**.
2.  Open the menu (⋮) of your panel's entry and choose **Reconfigure**.
3.  Enter the new details and click **Submit**. The PIN and the board password are not filled in: leave them empty to keep the current ones.

The integration contacts the panel with the new details, reads its configuration again and reloads. Your options, entities and entity IDs are kept; only a keypad enabled since, that reports a room temperature, gets its thermostat ticked.

??? note "What Reconfigure checks"

    *   If the panel cannot be reached, an error is shown and nothing is changed.
    *   An address already used by another configured panel is refused, and so is a PIN that does not match any user code of the panel.
    *   The board type (SmartLAN/SI or SmartLAN/G) cannot be changed here: remove the panel (see [Removing a panel](#removing-a-panel)) and add it again for that.

## When the PIN is no longer accepted { #reauthentication }

The integration looks the PIN up among the panel's user codes when it starts, when it checks the panel's programming (see [Re-reading the panel configuration](#re-reading-the-panel-configuration)), and again when the panel refuses a command for the PIN (at most once a minute). If the PIN no longer matches a user code (it was changed or deleted on the panel), Home Assistant asks for the current one:

1.  Go to **Settings** → **Devices & services** and open **Inim SmartLiving Alarm**: your panel's entry shows the request. It is also listed in **Settings** → **System** → **Repairs**.
2.  Open the request, enter the PIN of a user code of the panel and click **Submit**.

The integration checks the PIN and reads the panel's configuration, as **Reconfigure** does, then reloads. Until then the entities keep updating, but commands are refused.

For a SmartLAN/G board whose user name or password was changed, its replies can no longer be read: Home Assistant asks for the current user name and password; leave the PIN empty to keep the stored one. This happens when the integration starts, or once three reads in a row have failed this way while it runs; the entities are unavailable meanwhile.

The address and the port are not changed here: use **Reconfigure** for them, or to use another user code on purpose (see [Changing the connection details](#changing-the-connection-details-reconfigure)).

## Re-reading the panel configuration { #re-reading-the-panel-configuration }

The integration reads the panel's names and programming when you add it: the names of areas, zones, scenarios, user codes, keys, keypads, readers, expanders, timers, sirens and phone numbers (only their names); which keypads, readers, expanders and sirens are enabled; the zone setup and the scenario definitions; what the user code of the PIN may do (its areas, outputs, type and timer). If you change them on the panel later (from a keypad or the installer software), read them again with either:

*   the **Re-read panel configuration** button, in the *Configuration* section of your panel's device page, or
*   the **Re-read panel configuration** action, `inim_smartliving_alarm.reread_panel_configuration` (see [Actions](actions-events.md#action-reread-panel-configuration)).

Only administrators can use them, while automations always can. The integration then reloads with the new configuration. To see what it read, open the [configuration view](configuration-view.md).

The integration also checks by itself whether the panel's programming still matches the configuration it read: when it starts, once a week, after programming mode ends and after the panel did not answer for a while. If it differs, a repair says what changed and reads it again from there (see [The panel's programming has changed](troubleshooting.md#repair-configuration-changed)); nothing changes in Home Assistant until then.

??? note "What changes after a re-read"

    *   Your options are not changed, and entity IDs stay the same; entity names follow the new names from the panel. One exception: a keypad enabled since the last read that reports a room temperature gets its thermostat ticked; the thermostats you unticked stay unticked.
    *   The areas, zones and scenarios you import are not changed either: a zone wired later or a new scenario is listed, unticked, in the options under **Areas, zones, scenarios, outputs and thermostats**.
    *   If the panel cannot be reached, or it is in programming mode, an error is shown and the stored configuration is kept: in programming mode, try again when programming has ended.

## Removing a panel { #removing-a-panel }

Removing a panel from Home Assistant sends nothing to the panel: it keeps its programming, and its areas stay armed or disarmed as they are.

1.  **Include the zones bypassed by *Arm with bypass*** first, if some are still bypassed: once the panel is removed, Home Assistant no longer includes them again on disarm. The panel card lists them under *Bypassed zones*, marked *included again on disarm*.
2.  Go to **Settings** → **Devices & services** and open **Inim SmartLiving Alarm**.
3.  Open the menu (⋮) of your panel's entry and choose **Delete**. Do the same for each panel.

What goes with it:

*   The panel's device and its entities, with the names and entity IDs you gave them. Automations, scripts and dashboards that use them no longer find them.
*   Its options, its restricted users and their code, and its repairs.
*   The **Inim SmartLiving** page in the sidebar, once no panel is left.

What stays until you remove it yourself:

*   **The integration's dashboard**: it shows that no panel is loaded, or that its panel is no longer set up. Delete it under **Settings** → **Dashboards**.
*   **The alarm cards on your own dashboards**: remove them from those dashboards.
*   **Automations and scripts** that use the integration's actions or events.

### Removing the integration's files { #removing-the-files }

Once no panel is left, remove the integration itself:

=== "Marketplace (2026.11 or later)"

    When you delete the last panel, Home Assistant asks *Also uninstall Inim SmartLiving Alarm?*: choose **Uninstall**. Otherwise:

    1.  Go to **Settings** → **Marketplace** and open **Inim SmartLiving Alarm**.
    2.  Choose **Uninstall**.
    3.  Restart Home Assistant.

=== "HACS (2026.1 to 2026.10)"

    1.  In HACS, open **Inim SmartLiving Alarm**.
    2.  Open the menu (⋮) and choose **Remove**.
    3.  Restart Home Assistant.

=== "Manual"

    1.  Delete the `inim_smartliving_alarm` folder from your `config/custom_components` folder.
    2.  Restart Home Assistant.

After the restart, the integration's dashboard, and any dashboard with its cards, shows an error until you remove them.
