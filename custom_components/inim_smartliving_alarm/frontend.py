"""The integration's frontend module: the dashboard strategy.

The module in the frontend/ folder is served on a static path and loaded
by Home Assistant's frontend, once per Home Assistant, with the
integration's version in its URL so that an update is picked up.
"""

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN

# The static path of the frontend/ folder; not the domain alone, which a
# page of the integration may use later
URL_BASE = f"/{DOMAIN}_frontend"
MODULE = "inim-smartliving.js"
FOLDER = Path(__file__).parent / "frontend"

# The URL the module was added with, once it is added
DATA_MODULE_URL: HassKey[str] = HassKey(f"{DOMAIN}_module_url")


async def async_register_frontend(hass: HomeAssistant) -> None:
    """Serve the frontend/ folder and load its module, once."""
    if DATA_MODULE_URL in hass.data:
        return
    integration = await async_get_integration(hass, DOMAIN)
    url = f"{URL_BASE}/{MODULE}?v={integration.version}"
    hass.data[DATA_MODULE_URL] = url
    await hass.http.async_register_static_paths(
        [StaticPathConfig(URL_BASE, str(FOLDER), cache_headers=False)]
    )
    add_extra_js_url(hass, url)
