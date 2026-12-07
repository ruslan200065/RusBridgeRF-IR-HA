from homeassistant.exceptions import ConfigEntryNotReady
from .const import PLATFORMS
from .hub import Hub

async def async_setup(hass, config):
    return True

async def async_setup_entry(hass, entry):
    try:
        hub = Hub(hass, entry)
    except (ValueError, TypeError, KeyError) as exc:
        raise ConfigEntryNotReady("Invalid local bridge configuration") from exc
    await hub.start()
    entry.runtime_data = hub
    entry.async_on_unload(entry.add_update_listener(_reload))
    try:
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except Exception:
        hub.close()
        raise
    return True

async def _reload(hass, entry):
    await hass.config_entries.async_reload(entry.entry_id)

async def async_unload_entry(hass, entry):
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    entry.runtime_data.close()
    return True
