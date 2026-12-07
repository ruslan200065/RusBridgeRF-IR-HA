from homeassistant.components.button import ButtonEntity
from .entity import BridgeEntity

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([BridgeButton(entry.runtime_data, k) for k in (
        "learn", "cancel", "send", "delete", "refresh", "restore")])

class BridgeButton(BridgeEntity, ButtonEntity):
    @property
    def available(self):
        h = self.hub
        if self.translation_key == "refresh":
            return True
        if self.translation_key == "cancel":
            return h._learning_task is not None
        if h.operation != "idle":
            return False
        if self.translation_key == "delete":
            return h.selected in h.commands
        if self.translation_key == "send":
            return h.online and h.selected in h.commands
        return h.online

    async def async_press(self):
        await self.hub.run(self.translation_key)
