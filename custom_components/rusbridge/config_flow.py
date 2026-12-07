"""Configure an existing ESPHome bridge and select its receiver entities."""
import json
import re
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.selector import EntitySelector, EntitySelectorConfig
from .const import DOMAIN
from .model import KeyModel

class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    def async_get_options_flow(config_entry):
        return OptionsFlow()

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            node = user_input["node"].strip().replace("-", "_")
            registry = er.async_get(self.hass)
            ir = registry.async_get(user_input["ir_receiver"])
            rf = registry.async_get(user_input["rf_receiver"])
            if not re.fullmatch(r"[a-z0-9_]{1,63}", node):
                errors["node"] = "invalid_node"
            elif not ir or not rf or not ir.device_id or ir.device_id != rf.device_id or ir.platform != "esphome" or rf.platform != "esphome":
                errors["base"] = "invalid_receivers"
            elif not self.hass.services.has_service("esphome", node + "_bridge_status"):
                errors["base"] = "cannot_connect"
            else:
                try:
                    status = await self.hass.services.async_call(
                        "esphome", node + "_bridge_status", {}, blocking=True,
                        return_response=True)
                    if status.get("protocol") != 1 or status.get("frequency") != user_input["frequency"]:
                        errors["base"] = "incompatible"
                except Exception:
                    errors["base"] = "cannot_connect"
            if not errors:
                try:
                    raw = user_input.get("model", "").strip()
                    model = json.loads(raw) if raw else None
                    if model is not None:
                        KeyModel.from_dict(model)
                except (ValueError, KeyError, TypeError):
                    errors["model"] = "invalid_model"
            if not errors:
                await self.async_set_unique_id(ir.device_id)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=user_input["name"], data={
                    "node": node, "device_id": ir.device_id,
                    "ir_receiver": ir.id, "rf_receiver": rf.id,
                    "frequency": user_input["frequency"], "model": model,
                })
        schema = vol.Schema({
            vol.Required("name", default="RusBridge"): str,
            vol.Required("node", default="pult-ac-esphome"): str,
            vol.Required("ir_receiver"): EntitySelector(EntitySelectorConfig(domain="infrared", device_class="receiver")),
            vol.Required("rf_receiver"): EntitySelector(EntitySelectorConfig(domain="radio_frequency", device_class="receiver")),
            vol.Required("frequency", default=433920000): vol.All(vol.Coerce(int), vol.Range(min=433050000, max=434790000)),
            vol.Optional("model", default=""): str,
        })
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)


class OptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                raw = user_input.get("model", "").strip()
                model = json.loads(raw) if raw else None
                if model is not None:
                    KeyModel.from_dict(model)
                return self.async_create_entry(title="", data={"model": model})
            except (TypeError, ValueError, KeyError):
                errors["model"] = "invalid_model"
        model = self.config_entry.options.get("model", self.config_entry.data.get("model"))
        return self.async_show_form(step_id="init", errors=errors, data_schema=vol.Schema({
            vol.Optional("model", default=json.dumps(model, ensure_ascii=False) if model else ""): str,
        }))
