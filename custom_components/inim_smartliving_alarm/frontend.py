"""The integration's frontend: the dashboard strategy, the alarm cards and
the configuration page.

The frontend/ folder is served on a static path. Its dashboard and cards
modules are loaded by Home Assistant's frontend, once per Home Assistant; the
configuration page's module only when the page is opened. Both URLs carry
the integration's version, so that an update is picked up. The page is in
the sidebar, for admins only, while at least one panel is loaded.
"""

from pathlib import Path

from homeassistant.components import panel_custom
from homeassistant.components.frontend import add_extra_js_url, async_remove_panel
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.loader import async_get_integration
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN

# The static path of the frontend/ folder; not the domain alone, which a
# page of the integration may use later
URL_BASE = f"/{DOMAIN}_frontend"
MODULE = "inim-smartliving.js"
# The alarm cards, which the dashboard lays out
CARDS_MODULE = "inim-smartliving-cards.js"
FOLDER = Path(__file__).parent / "frontend"

# The configuration page: its module, element, sidebar entry and URL
PAGE_MODULE = "inim-smartliving-panel.js"
PAGE_ELEMENT = "inim-smartliving-panel"
PAGE_URL_PATH = "inim-smartliving"
PAGE_TITLE = "Inim SmartLiving"
PAGE_ICON = "mdi:shield-home"

# The URL the dashboard module was added with, once it is added
DATA_MODULE_URL: HassKey[str] = HassKey(f"{DOMAIN}_module_url")
# The URL the cards module was added with, once it is added
DATA_CARDS_URL: HassKey[str] = HassKey(f"{DOMAIN}_cards_url")
# The configuration page's module URL, while the page is registered
DATA_PAGE_URL: HassKey[str] = HassKey(f"{DOMAIN}_page_url")


async def async_register_frontend(hass: HomeAssistant) -> None:
    """Serve the frontend/ folder and load its two modules, once."""
    if DATA_MODULE_URL in hass.data:
        return
    integration = await async_get_integration(hass, DOMAIN)
    url = f"{URL_BASE}/{MODULE}?v={integration.version}"
    cards = f"{URL_BASE}/{CARDS_MODULE}?v={integration.version}"
    hass.data[DATA_MODULE_URL] = url
    hass.data[DATA_CARDS_URL] = cards
    await hass.http.async_register_static_paths(
        [StaticPathConfig(URL_BASE, str(FOLDER), cache_headers=False)]
    )
    add_extra_js_url(hass, url)
    add_extra_js_url(hass, cards)


async def async_register_page(hass: HomeAssistant) -> None:
    """Add the configuration page to the sidebar (admins only), once."""
    if DATA_PAGE_URL in hass.data:
        return
    integration = await async_get_integration(hass, DOMAIN)
    if DATA_PAGE_URL in hass.data:  # added meanwhile by another entry
        return
    url = f"{URL_BASE}/{PAGE_MODULE}?v={integration.version}"
    hass.data[DATA_PAGE_URL] = url
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PAGE_URL_PATH,
        webcomponent_name=PAGE_ELEMENT,
        sidebar_title=PAGE_TITLE,
        sidebar_icon=PAGE_ICON,
        module_url=url,
        require_admin=True,
    )


@callback
def async_remove_page_if_unused(hass: HomeAssistant, unloading: str) -> None:
    """Remove the configuration page once no panel but this one is loaded."""
    if DATA_PAGE_URL not in hass.data:
        return
    if any(
        entry.state is ConfigEntryState.LOADED and entry.entry_id != unloading
        for entry in hass.config_entries.async_entries(DOMAIN)
    ):
        return
    hass.data.pop(DATA_PAGE_URL)
    async_remove_panel(hass, PAGE_URL_PATH, warn_if_unknown=False)
