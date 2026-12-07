"""Named local command library exposed as a standard Home Assistant remote."""
from homeassistant.components.remote import RemoteEntity, RemoteEntityFeature
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity import DeviceInfo
from .const import DOMAIN

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([BridgeRemote(entry.runtime_data)])

class BridgeRemote(RemoteEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "remote"
    _attr_supported_features = RemoteEntityFeature.LEARN_COMMAND | RemoteEntityFeature.DELETE_COMMAND
    _attr_is_on = True
    _attr_should_poll = False

    def __init__(self, hub):
        self.hub = hub
        self._attr_unique_id = hub.entry.entry_id + "_remote"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, hub.entry.entry_id)}, name=hub.entry.title, manufacturer="RusBridge")

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        from homeassistant.helpers.dispatcher import async_dispatcher_connect
        self.async_on_remove(async_dispatcher_connect(self.hass, self.hub.changed, self.async_write_ha_state))

    @property
    def available(self):
        return self.hub.available

    @property
    def extra_state_attributes(self):
        return {"commands": [{"device": d, "command": c, "medium": s.medium}
                             for (d, c), s in sorted(self.hub.commands.items())]}

    async def async_turn_on(self, **kwargs):
        return

    async def async_turn_off(self, **kwargs):
        return

    async def async_learn_command(self, **kwargs):
        device = kwargs.get("device", "default")
        medium = kwargs.get("command_type", "ir")
        if medium not in ("ir", "rf"):
            raise HomeAssistantError("Use command_type ir or rf")
        for command in kwargs.get("command", []):
            await self.hub.learn(device, command, medium, int(kwargs.get("timeout", 30)))
        self.async_write_ha_state()

    async def async_send_command(self, command, **kwargs):
        device = kwargs.get("device", "default")
        repeats = int(kwargs.get("num_repeats", 1))
        gap = int(float(kwargs.get("delay_secs", 0.01)) * 1000)
        for name in command:
            await self.hub.send(device, name, repeats, gap)

    async def async_delete_command(self, **kwargs):
        for command in kwargs.get("command", []):
            await self.hub.delete(kwargs.get("device", "default"), command)
        self.async_write_ha_state()
