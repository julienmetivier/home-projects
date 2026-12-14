# midi-mqtt

Turns a KORG nanoPAD into a Home Assistant button panel. The script listens
for MIDI control-change messages from the pad and publishes each press and
release to an MQTT broker; Home Assistant automations react to those topics.

## Setup

```bash
cd midi-mqtt
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Plug in the nanoPAD, then:

```bash
python midi_to_mqtt.py
```

On start it prints the available MIDI ports and picks the first one whose name
contains `nanoPAD`.

## Configuration

Set at the top of [`midi_to_mqtt.py`](./midi_to_mqtt.py):

| Setting      | Value           | Meaning                          |
| ------------ | --------------- | -------------------------------- |
| `MQTT_HOST`  | `homeassistant.local` | Broker address (LAN)             |
| `MQTT_PORT`  | `1883`          | Broker port                      |
| `MQTT_TOPIC` | `midi/nanopad`  | Prefix for all published topics  |

The broker is used without authentication.

## What gets published

Pads must send **control change** (CC) messages; note messages are ignored.

| MIDI event                 | Topic                   | Payload |
| -------------------------- | ----------------------- | ------- |
| CC `<n>` with value > 0    | `midi/nanopad/<n>`      | `ON`    |
| CC `<n>` with value 0      | `midi/nanopad/<n>`      | `OFF`   |

Only state changes are sent: repeated values for the same control are dropped.

## Home Assistant

Example automation trigger for the pad sending CC 1:

```yaml
trigger:
  - platform: mqtt
    topic: midi/nanopad/1
    payload: "ON"
```

## Mapping

| CC | Home Assistant action |
| -- | --------------------- |
| _TODO_ |                   |
