"""Button entities: scenarios, panel commands and re-reading the configuration."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
import logging
from typing import Any, override

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import Unauthorized
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import SmartLivingPanel
from .const import (
    CONF_PANEL_NAME,
    DATA_COORDINATOR,
    DATA_INITIAL_PANEL_CONFIG,
    DATA_PANEL,
    DEFAULT_PANEL_NAME,
    DOMAIN,
)
from .coordinator import InimDataUpdateCoordinator
from .entity import entity_label, name_item, panel_device_info
from .errors import async_send_command
from .ha_code import Guard, guards_for_scenario, refuse_if_restricted
from .panel_config import async_reread_panel_configuration
from .protocol.commands import CommandResult
from .selection import (
    is_disarm_scenario,
    scenario_actions,
    scenarios_with_button,
)
from .stored_config import (
    scenario_label,
)
from .utils import async_activate_scenario

_LOGGER = logging.getLogger(__name__)

# Commands go through the panel's one connection, which sends them in turn
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Inim Alarm button entities (scenarios) from a config entry."""
    _LOGGER.debug(
        "Setting up Inim Alarm 'button' platform entities for entry: %s", entry.title
    )

    panel: SmartLivingPanel = hass.data[DOMAIN][entry.entry_id][DATA_PANEL]

    coordinator: InimDataUpdateCoordinator | None = hass.data[DOMAIN][
        entry.entry_id
    ].get(DATA_COORDINATOR)

    initial_panel_config = entry.data.get(DATA_INITIAL_PANEL_CONFIG, {})
    panel_display_name = entry.data.get(CONF_PANEL_NAME, DEFAULT_PANEL_NAME)

    async_add_entities(
        [
            InimRereadConfigurationButton(entry, panel_display_name),
            *(
                InimPanelCommandButton(panel, coordinator, entry, command)
                for command in PANEL_COMMANDS
            ),
        ]
    )

    buttons_to_add = []

    # A scenario that changes none of the user code's areas gets no button
    scenarios = scenarios_with_button(entry.options, initial_panel_config)
    _LOGGER.debug("Setting up scenario buttons for %s", scenarios)

    for number in scenarios:
        scenario_index_0_based = number - 1
        scenario_name = scenario_label(initial_panel_config, number)
        buttons_to_add.append(
            InimScenarioActivationButton(
                panel,
                coordinator,
                entry,
                initial_panel_config,
                panel_display_name,
                scenario_index_0_based,
                scenario_name,
            )
        )

    if buttons_to_add:
        async_add_entities(buttons_to_add)
    _LOGGER.info(
        "Added %s Inim Alarm scenario button entities for %s",
        len(buttons_to_add),
        entry.title,
    )


@dataclass(frozen=True, slots=True)
class PanelCommand:
    """A command for the whole panel, sent from a button."""

    key: str  # translation key, unique ID suffix and object ID
    icon: str
    send: Callable[[SmartLivingPanel], Awaitable[CommandResult]]
    # What it does that a restricted user needs the code for (none: open)
    guard: Guard | None = None


PANEL_COMMANDS = (
    # Resets the alarm of every area the user code may use, which turns the
    # sirens off (the vendor's "stop sirens")
    PanelCommand(
        "stop_sirens",
        "mdi:alarm-light-off",
        lambda panel: panel.stop_sirens(),
        Guard.STOP_SIRENS,
    ),
    PanelCommand(
        "clear_call_queue", "mdi:phone-cancel", lambda panel: panel.clear_call_queue()
    ),
)


class InimPanelCommandButton(ButtonEntity):
    """Button that sends one command for the whole panel."""

    _attr_has_entity_name = True

    def __init__(
        self,
        panel: SmartLivingPanel,
        coordinator: InimDataUpdateCoordinator | None,
        config_entry: ConfigEntry,
        command: PanelCommand,
    ) -> None:
        """Initialize the button."""
        self.panel = panel
        self._coordinator = coordinator
        self.config_entry = config_entry
        self._command = command
        self._attr_translation_key = command.key
        self._attr_unique_id = f"{config_entry.entry_id}_{command.key}"
        self._attr_icon = command.icon

    @property
    @override
    def suggested_object_id(self) -> str | None:
        """Return a suggested object ID for the entity."""
        return self._command.key

    @property
    @override
    def device_info(self) -> DeviceInfo:
        """Return device information for the entity."""
        return panel_device_info(self.config_entry)

    @override
    async def async_press(self) -> None:
        """Send the command; raise an error if the panel did not carry it out.

        A guarded command is refused for a restricted user (the alarm cards
        ask for the code).
        """
        _LOGGER.info("Button '%s' pressed", self.name)
        if self._command.guard is not None:
            refuse_if_restricted(
                self.config_entry,
                self._context,
                {self._command.guard},
                target=str(self.name),
            )
        try:
            await async_send_command(self._command.send(self.panel), str(self.name))
        finally:
            if self._coordinator is not None:
                await self._coordinator.async_request_refresh()


class InimScenarioActivationButton(ButtonEntity):
    """Representation of an Inim Alarm Scenario as a button."""

    def __init__(
        self,
        panel: SmartLivingPanel,
        coordinator: InimDataUpdateCoordinator | None,
        config_entry: ConfigEntry,
        initial_panel_config: dict[str, Any],
        panel_display_name: str,
        scenario_index_0_based: int,
        scenario_name: str,
    ) -> None:
        """Initialize the Inim Scenario activation button."""
        self.panel = panel
        self._coordinator = coordinator
        self.config_entry = config_entry
        self._initial_panel_config = initial_panel_config
        self._panel_display_name = panel_display_name
        self._scenario_index_0_based = scenario_index_0_based
        self._scenario_name = scenario_name

        name_item(
            self,
            "scenario_activate",
            "Scenario",
            self._scenario_index_0_based + 1,
            scenario_name,
        )
        self._attr_unique_id = (
            f"{config_entry.entry_id}_scenario_button_{self._scenario_index_0_based}"
        )
        self._attr_icon = "mdi:play-box"

    @property
    @override
    def suggested_object_id(self) -> str | None:
        """Return a suggested object ID for the entity."""
        return f"scenario_{self._scenario_index_0_based}"

    @property
    @override
    def device_info(self) -> DeviceInfo:
        """Return device information for the entity."""
        return panel_device_info(self.config_entry)

    @override
    async def async_press(self) -> None:
        """Handle the button press to activate the scenario."""
        action_name = f"activate scenario '{self._scenario_name}' (index {self._scenario_index_0_based})"
        _LOGGER.info("Button '%s' pressed: Attempting to %s", self.name, action_name)
        refuse_if_restricted(
            self.config_entry,
            self._context,
            guards_for_scenario(
                self._initial_panel_config, self._scenario_index_0_based + 1
            ),
            target=self._scenario_name,
        )
        # A refusal is explained by open zones unless the scenario only disarms
        is_disarm = is_disarm_scenario(
            self._initial_panel_config, self._scenario_index_0_based + 1
        )

        # Checks that no zone prevents it first; raises an error if not
        # carried out, after a notification and the activation-failed event
        await async_activate_scenario(
            self.hass,
            self.config_entry,
            self._coordinator,
            self.panel,
            self._initial_panel_config,
            self.unique_id,
            entity_label(self, self._scenario_name),
            self._scenario_index_0_based,
            action_name,
            is_disarm_scenario=is_disarm,
            action_key="activate_scenario",
        )

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the state attributes."""
        attrs = {
            "scenario_index": self._scenario_index_0_based,
            "scenario_name": self._scenario_name,
        }
        # Per area: keep, total, partial, instant or disarm
        if actions := scenario_actions(
            self._initial_panel_config, self._scenario_index_0_based + 1
        ):
            attrs["area_actions_details"] = actions
        return attrs


class InimRereadConfigurationButton(ButtonEntity):
    """Button that reads the panel configuration again and reloads the entry."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:database-refresh"

    def __init__(
        self,
        config_entry: ConfigEntry,
        panel_display_name: str,
    ) -> None:
        """Initialize the button."""
        self.config_entry = config_entry
        self._panel_display_name = panel_display_name
        self._attr_has_entity_name = True
        self._attr_translation_key = "reread_panel_configuration"
        self._attr_unique_id = f"{config_entry.entry_id}_reread_panel_configuration"

    @property
    @override
    def suggested_object_id(self) -> str | None:
        """Return a suggested object ID for the entity."""
        return "reread_panel_configuration"

    @property
    @override
    def device_info(self) -> DeviceInfo:
        """Return device information for the entity."""
        return panel_device_info(self.config_entry)

    @override
    async def async_press(self) -> None:
        """Read the panel configuration again and reload the entry.

        As the action, only for administrators and automations (no user).
        """
        if self._context is not None and (user_id := self._context.user_id):
            user = await self.hass.auth.async_get_user(user_id)
            if user is None or not user.is_admin:
                raise Unauthorized(context=self._context)
        await async_reread_panel_configuration(self.hass, self.config_entry)
