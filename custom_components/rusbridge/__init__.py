"""RusBridge config-entry lifecycle and local actions."""
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady, HomeAssistantError
import voluptuous as vol
from .const import DOMAIN, PLATFORMS
from .hub import Hub

async def async_setup(hass: HomeAssistant, config):
    return True

async def async_setup_entry(hass, entry):
    try:
        hub = Hub(hass, entry)
    except (ValueError, TypeError, KeyError) as exc:
        raise ConfigEntryNotReady("Invalid local bridge configuration") from exc
    await hub.start()
    entry.runtime_data = hub
    try:
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except Exception:
        hub.close()
        raise
    return True

async def async_unload_entry(hass, entry):
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    entry.runtime_data.close()
    return True
