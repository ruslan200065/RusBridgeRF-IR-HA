from homeassistant.components.text import TextEntity, TextMode
from homeassistant.exceptions import HomeAssistantError
from .entity import BridgeEntity

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([BridgeText(entry.runtime_data, k) for k in ("device", "command")])

class BridgeText(BridgeEntity, TextEntity):
    _attr_native_min = 1
    _attr_native_max = 64
    _attr_mode = TextMode.TEXT

    @property
    def native_value(self):
        return self.hub.settings[self.translation_key]

    async def async_set_value(self, value):
        value = value.strip()
        if not 1 <= len(value) <= 64:
            raise HomeAssistantError("Enter 1–64 characters")
        self.hub.settings[self.translation_key] = value
        self.hub.notify()
