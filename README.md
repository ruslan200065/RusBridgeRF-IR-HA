# RusBridge RF/IR HA

[Русский](README.ru.md) | English

Local infrared and sub-GHz gateway for Home Assistant using ESPHome and CC1101.

> Development preview. Firmware compilation and end-to-end hardware validation are pending. Do not replace a working installation without a backup.

## Architecture

ESPHome handles radio switching and pulse timing. Home Assistant stores named commands and performs optional passive key classification locally.

## Installation

1. Back up your existing ESPHome configuration.
2. Copy the files in [firmware](firmware/) into the ESPHome configuration directory and populate secrets.yaml using the example.
3. Compile the ESP8266 configuration before flashing. Verify wiring against the table below.
4. Add the node to Home Assistant using ESPHome and enable permission to perform Home Assistant actions.
5. In HACS, add this repository as a custom Integration repository, install RusBridge, and restart Home Assistant.
6. Add RusBridge in Settings → Devices & services. Select the IR and RF receivers belonging to your bridge.

| Signal | GPIO |
|---|---|
| CC1101 SCK | 14 |
| CC1101 MISO | 12 |
| CC1101 MOSI | 13 |
| CC1101 CS | 2 |
| CC1101 GDO0 | 3 |
| IR TX | 4 |
| IR RX | 5 |

CC1101 requires 3.3 V. GPIO2 must remain high during boot.

## Learn a remote in Home Assistant (0.2.0)

Open **Settings → Devices & services → RusBridge RF/IR → your RusBridge device**. The integration provides native Home Assistant controls:

1. Enter **Device name** (e.g. TV) and **Command name** (e.g. Power).
2. Choose **Learning medium**: IR or RF (OOK). Set **Learning timeout**.
3. Press **Start learning**, then press the button on the physical household remote.
4. Check **Current operation**, **Last capture**, **Last error**, and **Saved commands**.
5. Select the saved command, set **Send repeats**, and press **Send selected command**.
6. Use **Cancel learning** to abort or **Delete selected command** to remove a saved command.

Commands are stored on Home Assistant, separately for each bridge. RF learning temporarily selects the OOK profile; the firmware restores its default receive profile after learning or timeout. IR learning does not require an RF mode change.

For automations, the standard `remote.send_command` action can send a named command using its device and command names. The integration's **Configure** option accepts the local BMW model JSON without deleting the integration entry.

### Diagnostics

Bridge online, radio health, current radio mode, current operation, command count, last error, last capture, frame count, recognized key presses and model loaded are displayed separately. Native RF entities show the timestamp of the most recent action, not an online status. Unknown before first transmission is normal.

**Migration from 0.1.0:** update the integration in HACS and restart HA. No firmware changes are required for these controls if the existing protocol-1 bridge is installed. Existing stored commands are retained. This is still a development preview: live HA and hardware tests remain pending.

## Scope

IR and fixed-frequency OOK household remotes; optional passive BMW classification using a locally supplied model. No vehicle-key transmission or rolling-code replay. A single radio cannot receive two modulation profiles simultaneously. RF learning and sending temporarily interrupt the passive receiver. ESP32 support and arbitrary RF modulation are not yet implemented.

## Status

Experimental 0.2.0. API compatibility, compilation and physical operation must be verified before production use.
