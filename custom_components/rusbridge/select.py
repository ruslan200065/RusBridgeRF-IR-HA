import json
from homeassistant.components.select import SelectEntity
from homeassistant.exceptions import HomeAssistantError
from .entity import BridgeEntity

EMPTY = "—"
def labels(commands):
    # JSON encoding is reversible and avoids ambiguous delimiters in names.
    return {json.dumps(list(key), ensure_ascii=False, separators=(",", ":")): key
            for key in sorted(commands)}

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([BridgeSelect(entry.runtime_data, key) for key in ("medium", "saved_command")])

class BridgeSelect(BridgeEntity, SelectEntity):
    @property
    def options(self):
        if self.translation_key == "medium":
            return ["ir", "rf"]
        return list(labels(self.hub.commands)) or [EMPTY]

    @property
    def current_option(self):
        if self.translation_key == "medium":
            return self.hub.settings["medium"]
        return next((label for label, key in labels(self.hub.commands).items()
                     if key == self.hub.selected), EMPTY if not self.hub.commands else None)

    async def async_select_option(self, option):
        if self.translation_key == "medium":
            if option not in self.options:
                raise HomeAssistantError("Invalid medium")
            self.hub.settings["medium"] = option
        else:
            self.hub.selected = labels(self.hub.commands).get(option)
        self.hub.notify()
