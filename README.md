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

## Scope

IR and fixed-frequency OOK household remotes; optional passive BMW classification using a locally supplied model. No vehicle-key transmission or rolling-code replay. A single radio cannot receive two modulation profiles simultaneously. RF learning and sending temporarily interrupt the passive receiver. ESP32 support and arbitrary RF modulation are not yet implemented.

## Status

Experimental 0.1.0. API compatibility, compilation and physical operation must be verified before production use.
