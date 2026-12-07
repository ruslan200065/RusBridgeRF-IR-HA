from homeassistant.components.binary_sensor import BinarySensorEntity, BinarySensorDeviceClass
from .entity import BridgeEntity

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([BridgeBinary(entry.runtime_data, key)
                        for key in ("online", "radio_ok", "model_loaded")])

class BridgeBinary(BridgeEntity, BinarySensorEntity):
    @property
    def is_on(self):
        h = self.hub
        return {"online": h.online, "radio_ok": bool(h.online and h.status.get("radio_ok")),
                "model_loaded": h.model is not None}[self.translation_key]

    @property
    def device_class(self):
        return BinarySensorDeviceClass.CONNECTIVITY if self.translation_key == "online" else None
