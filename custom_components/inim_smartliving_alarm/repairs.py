"""Fix flows of the integration's repair issues (see issues.py).

- configuration_changed: reads the panel configuration again, stores it
  and reloads the entry, as the Re-read panel configuration button does
  (reads only);
- leftover_entities: removes the entities that are no longer created or
  updated from Home Assistant (nothing is sent to the panel).
"""

import logging
from typing import TYPE_CHECKING, Any, override

from homeassistant.components.repairs import RepairsFlow
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er, issue_registry as ir
import voluptuous as vol

from . import issues
from .const import DOMAIN
from .panel_config import (
    AUTH_FAILED,
    PANEL_PROGRAMMING,
    PanelConfigError,
    PanelUnreachable,
    async_store_panel_configuration,
)

if TYPE_CHECKING:
    # Typed result of repair flows (Home Assistant 2026.10 and later)
    from homeassistant.components.repairs.models import RepairsFlowResult

_LOGGER = logging.getLogger(__name__)


async def async_create_fix_flow(
    hass: HomeAssistant,
    issue_id: str,
    data: dict[str, str | int | float | None] | None,
) -> RepairsFlow:
    """The fix flow of one of the integration's fixable issues."""
    entry_id = str((data or {}).get(issues.ENTRY_ID, ""))
    if issue_id.startswith(f"{issues.LEFTOVER_ENTITIES}_"):
        return LeftoverEntitiesFlow(entry_id, issue_id)
    return ConfigurationChangedFlow(entry_id, issue_id)


class _EntryFlow(RepairsFlow):
    """A fix flow for one entry's issue."""

    def __init__(self, entry_id: str, issue_id: str) -> None:
        """For the entry the issue belongs to."""
        self._entry_id = entry_id
        self._issue_id = issue_id

    def _entry(self) -> ConfigEntry | None:
        return self.hass.config_entries.async_get_entry(self._entry_id)

    def _issue_placeholder(self, key: str) -> str:
        """A placeholder of the issue's own text, shown by the first step."""
        issue = ir.async_get(self.hass).async_get_issue(DOMAIN, self._issue_id)
        placeholders = (issue.translation_placeholders if issue else None) or {}
        return placeholders.get(key, "-")

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> "RepairsFlowResult":
        """Start with the confirmation."""
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> "RepairsFlowResult":
        """Implemented by each flow."""
        raise NotImplementedError


class ConfigurationChangedFlow(_EntryFlow):
    """Read the panel configuration again and reload the entry."""

    @override
    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> "RepairsFlowResult":
        """Ask, then read and store the configuration."""
        entry = self._entry()
        if entry is None or entry.state is not ConfigEntryState.LOADED:
            return self.async_abort(reason="entry_not_loaded")
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                await async_store_panel_configuration(self.hass, entry)
            except PanelUnreachable:
                errors["base"] = "cannot_connect"
            except PanelConfigError as err:
                errors["base"] = {
                    PANEL_PROGRAMMING: "panel_programming",
                    AUTH_FAILED: "auth_failed",
                }.get(err.key, "invalid_panel_configuration")
            else:
                return self.async_create_entry(data={})
        return self.async_show_form(
            step_id="confirm",
            data_schema=vol.Schema({}),
            errors=errors,
            description_placeholders={
                "title": entry.title,
                "changes": self._issue_placeholder("changes"),
            },
        )


class LeftoverEntitiesFlow(_EntryFlow):
    """Remove the entities that are no longer created or updated."""

    @override
    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> "RepairsFlowResult":
        """List the entities, then remove them from the entity registry."""
        entry = self._entry()
        if entry is None:
            return self.async_abort(reason="nothing_left")
        leftovers = issues.leftover_entities(self.hass, entry)
        if not leftovers:
            return self.async_abort(reason="nothing_left")
        if user_input is not None:
            registry = er.async_get(self.hass)
            for entity_id in leftovers:
                registry.async_remove(entity_id)
            _LOGGER.info(
                "%s: removed the entities that were no longer updated: %s",
                entry.title,
                ", ".join(leftovers),
            )
            return self.async_create_entry(data={})
        return self.async_show_form(
            step_id="confirm",
            data_schema=vol.Schema({}),
            description_placeholders={
                "title": entry.title,
                "count": str(len(leftovers)),
                "entities": ", ".join(leftovers),
            },
        )
