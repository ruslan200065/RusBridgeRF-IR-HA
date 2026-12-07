"""Bridge transport, learning, persistence and server-side BMW events."""
import asyncio
import logging
import time
from homeassistant.components import infrared, radio_frequency
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.storage import Store
from .const import DOMAIN, FRAME_EVENT, MAX_COMMANDS
from .model import KeyModel
from .signals import Signal, name_key

_LOGGER = logging.getLogger(__name__)

class Hub:
    def __init__(self, hass, entry):
        self.hass, self.entry = hass, entry
        self.data = entry.data
        self.node = self.data["node"]
        self.frequency = self.data["frequency"]
        self.model = KeyModel.from_dict(self.data["model"]) if self.data.get("model") else None
        self.store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self.commands = {}
        self.lock = asyncio.Lock()
        self.last_button = None
        self.last_seen = 0.0
        self.unsub = None
        self.signal = f"{DOMAIN}_{entry.entry_id}_button"

    async def start(self):
        saved = await self.store.async_load() or {}
        for item in saved.get("commands", []):
            try:
                key = name_key(item["device"], item["command"])
                self.commands[key] = Signal.from_dict(item["signal"])
            except (KeyError, TypeError, ValueError):
                _LOGGER.warning("Skipping invalid stored command")
        self.unsub = self.hass.bus.async_listen(FRAME_EVENT, self.on_frame)

    def close(self):
        if self.unsub:
            self.unsub()
            self.unsub = None

    @property
    def available(self):
        return self.hass.services.has_service("esphome", self.node + "_bridge_status")

    async def call(self, action, data=None, response=False):
        name = f"{self.node}_bridge_{action}"
        if not self.hass.services.has_service("esphome", name):
            raise HomeAssistantError("RusBridge ESPHome action unavailable")
        async with asyncio.timeout(12):
            return await self.hass.services.async_call(
                "esphome", name, data or {}, blocking=True, return_response=response)

    @callback
    def on_frame(self, event):
        if self.model is None or event.data.get("device_id") != self.data["device_id"]:
            return
        try:
            raw = event.data["packet"]
            if not isinstance(raw, str):
                return
            if raw.startswith("h"):
                raw = raw[1:]
            if len(raw) != 32:
                return
            result = self.model.decode(bytes.fromhex(raw))
        except (KeyError, TypeError, ValueError):
            return
        if result.button is None:
            return
        now = time.monotonic()
        duplicate = self.last_button == result.button and now - self.last_seen < 0.7
        self.last_button, self.last_seen = result.button, now
        if duplicate:
            return
        async_dispatcher_send(self.hass, self.signal, result.button)
        self.hass.bus.async_fire("rusbridge_bmw", {
            "device_id": self.data["device_id"], "button": result.button,
            "context": result.context, "score": result.score, "margin": result.margin,
        })

    async def save(self):
        await self.store.async_save({"commands": [
            {"device": d, "command": c, "signal": s.as_dict()}
            for (d, c), s in sorted(self.commands.items())]})

    async def learn(self, device, command, medium, timeout, frequency=None):
        key = name_key(device, command)
        if key not in self.commands and len(self.commands) >= MAX_COMMANDS:
            raise HomeAssistantError("Command library is full")
        if medium not in ("ir", "rf") or not 1 <= timeout <= 60:
            raise HomeAssistantError("Invalid learning parameters")
        freq = frequency or (38000 if medium == "ir" else self.frequency)
        if medium == "rf" and freq != self.frequency:
            raise HomeAssistantError("RF frequency does not match bridge")
        async with self.lock:
            future = self.hass.loop.create_future()
            registry = er.async_get(self.hass)
            entity = registry.async_get_entry(self.data[medium + "_receiver"])
            if entity is None:
                raise HomeAssistantError("Receiver removed")
            accepting = False

            @callback
            def received(signal):
                if not accepting or future.done():
                    return False
                try:
                    values = list(signal.timings)
                    # Receiver may include a trailing idle space; it is not part
                    # of the active signal and is replaced by the send gap.
                    if values and values[-1] < -20_000:
                        values.pop()
                    captured = Signal.make(medium, freq, values)
                except (TypeError, ValueError, AttributeError):
                    return False
                future.set_result(captured)
                return True

            helper = infrared if medium == "ir" else radio_frequency
            unsubscribe = helper.async_subscribe_receiver(self.hass, entity.entity_id, received)
            try:
                if medium == "rf":
                    await self.call("learn", {"seconds": int(timeout)})
                accepting = True
                async with asyncio.timeout(timeout):
                    captured = await future
                self.commands[key] = captured
                await self.save()
            except TimeoutError as exc:
                raise HomeAssistantError("No valid signal received before timeout") from exc
            finally:
                unsubscribe()
                if medium == "rf":
                    try:
                        await self.call("restore")
                    except Exception:
                        _LOGGER.warning("Restore request failed; firmware watchdog will restore RX")

    async def send_signal(self, signal, repeats=1, gap=10):
        if not 1 <= repeats <= 5 or not 0 <= gap <= 500:
            raise HomeAssistantError("Invalid repeat or gap")
        if repeats * sum(map(abs, signal.timings)) + (repeats - 1) * gap * 1000 > 1_000_000:
            raise HomeAssistantError("Transmission exceeds duration limit")
        if signal.medium == "rf" and signal.frequency != self.frequency:
            raise HomeAssistantError("RF frequency does not match bridge")
        data = {"timings": list(signal.timings), "repeats": repeats, "wait_ms": gap}
        if signal.medium == "ir":
            data["frequency"] = signal.frequency
        async with self.lock:
            await self.call("send_" + signal.medium, data)

    async def send(self, device, command, repeats=1, gap=10):
        key = name_key(device, command)
        if key not in self.commands:
            raise HomeAssistantError("Command not found")
        await self.send_signal(self.commands[key], repeats, gap)

    async def delete(self, device, command):
        async with self.lock:
            self.commands.pop(name_key(device, command), None)
            await self.save()
