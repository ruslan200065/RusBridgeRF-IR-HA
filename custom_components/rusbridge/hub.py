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
from homeassistant.helpers.event import async_track_time_interval
from datetime import timedelta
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
        raw_model = entry.options.get("model", self.data.get("model"))
        self.model = KeyModel.from_dict(raw_model) if raw_model else None
        self.store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self.commands = {}
        self.lock = asyncio.Lock()
        self.last_button = None
        self.last_seen = 0.0
        self.unsub = None
        self.signal = f"{DOMAIN}_{entry.entry_id}_button"
        self.changed = self.signal + "_changed"
        self.status = {}
        self.online = False
        self.operation = "idle"
        self.last_error = ""
        self.frames = 0
        self.recognized = 0
        self.last_capture = None
        self.settings = {"device": "TV", "command": "Power", "medium": "ir", "timeout": 30, "repeats": 1}
        self.selected = None
        self._stop_poll = None
        self._learning_task = None

    async def start(self):
        saved = await self.store.async_load() or {}
        for item in saved.get("commands", []):
            try:
                key = name_key(item["device"], item["command"])
                self.commands[key] = Signal.from_dict(item["signal"])
            except (KeyError, TypeError, ValueError):
                _LOGGER.warning("Skipping invalid stored command")
        self.unsub = self.hass.bus.async_listen(FRAME_EVENT, self.on_frame)
        self.selected = next(iter(sorted(self.commands)), None)
        await self.refresh()
        self._stop_poll = async_track_time_interval(self.hass, self.refresh, timedelta(seconds=10))

    def close(self):
        if self._stop_poll:
            self._stop_poll()
            self._stop_poll = None
        if self._learning_task:
            self._learning_task.cancel()
        if self.unsub:
            self.unsub()
            self.unsub = None

    @property
    def available(self):
        return self.online

    @callback
    def notify(self):
        async_dispatcher_send(self.hass, self.changed)

    async def refresh(self, now=None):
        if self.lock.locked():
            return
        try:
            data = await self.call("status", response=True)
            self.online = isinstance(data, dict) and data.get("protocol") == 1
            self.status = data if self.online else {}
        except Exception as exc:
            self.online = False
            self.status = {}
            self.last_error = str(exc)[:250]
        self.notify()

    @property
    def radio_mode(self):
        if not self.online:
            return "offline"
        if not self.status.get("radio_ok"):
            return "error"
        if self.operation == "learning_rf" or self.status.get("learning"):
            return "ook_learning"
        if self.operation == "sending_rf":
            return "ook_tx"
        return "fsk_rx" if self.status.get("bmw_rx") else "restoring"

    async def run(self, action):
        if action == "cancel":
            if self._learning_task and not self._learning_task.done():
                self._learning_task.cancel()
                await asyncio.gather(self._learning_task, return_exceptions=True)
            return
        if self.operation != "idle":
            raise HomeAssistantError("Bridge is busy")
        self.last_error = ""
        try:
            if action == "learn":
                settings = dict(self.settings)
                self.operation = "learning_" + settings["medium"]
                self.notify()
                self._learning_task = self.hass.async_create_task(self._learn_ui(settings))
                return
            if action == "refresh":
                await self.refresh()
            elif action == "restore":
                await self.call("restore")
            elif action in ("send", "delete"):
                if self.selected not in self.commands:
                    raise HomeAssistantError("Select a saved command first")
                device, command = self.selected
                if action == "send":
                    await self.send(device, command, self.settings["repeats"])
                else:
                    await self.delete(device, command)
            else:
                raise HomeAssistantError("Unknown action")
        except Exception as exc:
            self.last_error = str(exc)[:250]
            raise
        finally:
            self.notify()

    async def _learn_ui(self, settings):
        try:
            await self.learn(settings["device"], settings["command"], settings["medium"], settings["timeout"])
        except asyncio.CancelledError:
            self.last_error = "Learning cancelled"
            raise
        except Exception as exc:
            self.last_error = str(exc)[:250]
        finally:
            self.operation = "idle"
            self._learning_task = None
            await self.refresh()
            self.notify()

    async def call(self, action, data=None, response=False):
        name = f"{self.node}_bridge_{action}"
        if not self.hass.services.has_service("esphome", name):
            raise HomeAssistantError("RusBridge ESPHome action unavailable")
        async with asyncio.timeout(12):
            return await self.hass.services.async_call(
                "esphome", name, data or {}, blocking=True, return_response=response)

    @callback
    def on_frame(self, event):
        if event.data.get("device_id") != self.data["device_id"]:
            return
        try:
            raw = event.data["packet"]
            if not isinstance(raw, str):
                return
            if raw.startswith("h"):
                raw = raw[1:]
            if len(raw) != 32:
                return
            packet = bytes.fromhex(raw)
            self.frames += 1
            if self.model is None:
                return
            result = self.model.decode(packet)
        except (KeyError, TypeError, ValueError):
            return
        if result.button is None:
            return
        now = time.monotonic()
        duplicate = self.last_button == result.button and now - self.last_seen < 0.7
        self.last_button, self.last_seen = result.button, now
        if duplicate:
            return
        self.recognized += 1
        async_dispatcher_send(self.hass, self.signal, result.button)
        self.notify()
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
                    carrier = getattr(signal, "modulation", None) if medium == "ir" else getattr(signal, "frequency", None)
                    actual = carrier if type(carrier) is int and carrier > 0 else freq
                    if medium == "rf" and actual != self.frequency:
                        return False
                    captured = Signal.make(medium, actual, values)
                except (TypeError, ValueError, AttributeError):
                    return False
                future.set_result(captured)
                return True

            helper = infrared if medium == "ir" else radio_frequency
            unsubscribe = helper.async_subscribe_receiver(self.hass, entity.entity_id, received)
            self.operation = "learning_" + medium
            self.notify()
            try:
                if medium == "rf":
                    await self.call("learn", {"seconds": int(timeout)})
                accepting = True
                async with asyncio.timeout(timeout):
                    captured = await future
                previous = self.commands.get(key)
                self.commands[key] = captured
                try:
                    await self.save()
                except Exception:
                    if previous is None:
                        self.commands.pop(key, None)
                    else:
                        self.commands[key] = previous
                    raise
                self.selected = key
                self.last_capture = f"{captured.medium.upper()}: {len(captured.timings)} pulses / {captured.frequency} Hz"
            except TimeoutError as exc:
                raise HomeAssistantError("No valid signal received before timeout") from exc
            finally:
                unsubscribe()
                if medium == "rf":
                    try:
                        await self.call("restore")
                    except Exception:
                        _LOGGER.warning("Restore request failed; firmware watchdog will restore RX")
                self.operation = "idle"
                self.notify()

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
            self.operation = "sending_" + signal.medium
            self.notify()
            try:
                await self.call("send_" + signal.medium, data)
            finally:
                self.operation = "idle"
                self.notify()
        await self.refresh()

    async def send(self, device, command, repeats=1, gap=10):
        key = name_key(device, command)
        if key not in self.commands:
            raise HomeAssistantError("Command not found")
        await self.send_signal(self.commands[key], repeats, gap)

    async def delete(self, device, command):
        async with self.lock:
            key = name_key(device, command)
            previous = self.commands.pop(key, None)
            try:
                await self.save()
            except Exception:
                if previous is not None:
                    self.commands[key] = previous
                raise
            if self.selected == key:
                self.selected = next(iter(sorted(self.commands)), None)
            self.notify()
