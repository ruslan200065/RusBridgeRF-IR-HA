from homeassistant.components.sensor import SensorEntity
from .entity import BridgeEntity

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([BridgeSensor(entry.runtime_data, key) for key in (
        "radio_mode", "operation", "command_count", "last_error",
        "last_capture", "frame_count", "recognized_count", "last_button", "frequency")])

class BridgeSensor(BridgeEntity, SensorEntity):
    @property
    def native_value(self):
        h = self.hub
        return {
            "radio_mode": h.radio_mode, "operation": h.operation,
            "command_count": len(h.commands), "last_error": h.last_error or "—",
            "last_capture": h.last_capture or "—", "frame_count": h.frames,
            "recognized_count": h.recognized, "last_button": h.last_button or "—",
            "frequency": h.frequency,
        }[self.translation_key]

    @property
    def native_unit_of_measurement(self):
        return "Hz" if self.translation_key == "frequency" else None
