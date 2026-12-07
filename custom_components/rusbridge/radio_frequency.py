"""Native RF transmitter backed by the guarded hardware action."""
from homeassistant.components.radio_frequency import RadioFrequencyTransmitterEntity
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity import DeviceInfo
from .const import DOMAIN
from .signals import Signal

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([BridgeTransmitter(entry.runtime_data)])

class BridgeTransmitter(RadioFrequencyTransmitterEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "rf_transmitter"

    def __init__(self, hub):
        self.hub = hub
        self._attr_unique_id = hub.entry.entry_id + "_rf_tx"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, hub.entry.entry_id)}, name=hub.entry.title, manufacturer="RusBridge")

    @property
    def supported_frequency_ranges(self):
        return [(self.hub.frequency, self.hub.frequency)]

    @property
    def available(self):
        return self.hub.available

    async def async_send_command(self, command):
        try:
            signal = Signal.make("rf", command.frequency, command.get_raw_timings())
        except ValueError as exc:
            raise HomeAssistantError(str(exc)) from exc
        await self.hub.send_signal(signal, command.repeat_count or 1)
