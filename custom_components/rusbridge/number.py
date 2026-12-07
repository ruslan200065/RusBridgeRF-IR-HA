from homeassistant.components.number import NumberEntity, NumberMode
from .entity import BridgeEntity

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([BridgeNumber(entry.runtime_data, k) for k in ("timeout", "repeats")])

class BridgeNumber(BridgeEntity, NumberEntity):
    _attr_native_min_value = 1
    _attr_native_step = 1
    _attr_mode = NumberMode.BOX

    @property
    def native_max_value(self):
        return 60 if self.translation_key == "timeout" else 5

    @property
    def native_value(self):
        return self.hub.settings[self.translation_key]

    async def async_set_native_value(self, value):
        if not 1 <= value <= self.native_max_value or int(value) != value:
            raise ValueError("Invalid setting")
        self.hub.settings[self.translation_key] = int(value)
        self.hub.notify()
