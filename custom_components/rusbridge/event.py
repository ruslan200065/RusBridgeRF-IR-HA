"""Passive button classification as a Home Assistant event entity."""
from homeassistant.components.event import EventEntity
from homeassistant.core import callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import DeviceInfo
from .const import DOMAIN, BUTTONS

async def async_setup_entry(hass, entry, async_add_entities):
    if entry.runtime_data.model is not None:
        async_add_entities([KeyEvent(entry.runtime_data)])

class KeyEvent(EventEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "bmw"
    _attr_event_types = list(BUTTONS)
    _attr_should_poll = False

    def __init__(self, hub):
        self.hub = hub
        self._attr_unique_id = hub.entry.entry_id + "_bmw"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, hub.entry.entry_id)}, name=hub.entry.title, manufacturer="RusBridge")

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.async_on_remove(async_dispatcher_connect(self.hass, self.hub.signal, self._received))

    @callback
    def _received(self, button):
        self._trigger_event(button)
        self.async_write_ha_state()
