# midi-mqtt

Turns a KORG nanoPAD into a Home Assistant button panel. The script listens
for MIDI control-change messages from the pad and publishes each press and
release to an MQTT broker; Home Assistant automations react to those topics.

## How it all fits together

```mermaid
flowchart LR
    pad["KORG nanoPAD<br/>pad press"] -- "USB MIDI<br/>(control change)" --> pi["Raspberry Pi midibridge<br/>midi_to_mqtt.py"]
    pi -- "MQTT publish<br/>midi/nanopad/&lt;cc&gt; = ON / OFF" --> broker["MQTT broker<br/>(on the Home Assistant machine)"]
    broker --> ha["Home Assistant<br/>automations (MQTT trigger)"]
    ha -- "light.toggle / turn_off" --> lights["Room lights"]
    ha -- "select WLED preset<br/>(directly or via scene)" --> wled["WLED Bar Light<br/>loads stored preset"]
```

1. **Pad press:** the nanoPAD sends a MIDI control-change message (CC number
   = which pad, value > 0 = pressed, 0 = released).
2. **Pi:** `midi_to_mqtt.py` (systemd service `midi-bridge`) turns it into an
   MQTT message `midi/nanopad/<cc>` with payload `ON` or `OFF`, sent only when
   the state changes.
3. **Broker:** runs on the same machine as Home Assistant.
4. **Home Assistant:** one automation per pad, each triggered by its topic with
   payload `ON` (release `OFF` messages are ignored). Automations either act on
   lights directly or activate a scene.
5. **Bar Light presets:** an automation either selects a WLED preset by name
   directly (`select.wled_preset`) or via a scene that does the same. The
   colours and animation live in that preset **on the WLED device itself**,
   not in Home Assistant.

Home Assistant's config lives in `/home/julien/homeassistant/` on its host
(`automations.yaml`, `scenes.yaml`).

## Where it runs

| What             | Where                                                        |
| ---------------- | ------------------------------------------------------------ |
| Host             | Raspberry Pi `midibridge` (reachable as `midibridge.local`), Raspberry Pi OS based on Debian 13 (trixie), 64-bit |
| User             | `julien`                                                     |
| Script           | `/home/julien/midi_to_mqtt.py`                               |
| Python venv      | `/home/julien/midi-env`                                      |
| Boot service     | `/etc/systemd/system/midi-bridge.service` (copy in [`midi-bridge.service`](./midi-bridge.service)) |
| Broker settings  | `/home/julien/midi-bridge.env` (not in git, template in [`midi-bridge.env.example`](./midi-bridge.env.example)) |
| MQTT broker      | Home Assistant's MQTT broker, port `1883`                    |

The Pi runs headless (boots to console, no desktop). The nanoPAD plugs into
it over USB.

## Setting up a brand-new Raspberry Pi

### 1. Flash the SD card

With Raspberry Pi Imager, flash **Raspberry Pi OS (64-bit)**. In the
customisation settings, set:

- hostname: `midibridge`
- username: `julien` (the service file assumes this user and home folder)
- Wi-Fi, if not on Ethernet
- **Enable SSH**

Boot the Pi. If possible, give it a fixed IP (DHCP reservation) in the router.

### 2. Let your Mac SSH in without a password

From the Mac:

```bash
ssh-copy-id julien@midibridge.local
```

### 3. Boot to console instead of the desktop (optional, saves resources)

On the Pi:

```bash
sudo systemctl set-default multi-user.target
sudo systemctl disable lightdm
```

### 4. Install system packages

```bash
sudo apt update
sudo apt install -y python3-venv python3-full alsa-utils libasound2-dev libjack-jackd2-dev
```

`libasound2-dev` and `libjack-jackd2-dev` are needed to build `python-rtmidi`.

### 5. Copy the files over

From the Mac, in this folder of the repo:

```bash
scp midi_to_mqtt.py requirements.txt midi-bridge.service midi-bridge.env.example julien@midibridge.local:~
```

### 6. Point it at Home Assistant

On the Pi, create the settings file and set `MQTT_HOST` to Home Assistant's
IP address or hostname:

```bash
mv ~/midi-bridge.env.example ~/midi-bridge.env
nano ~/midi-bridge.env
```

### 7. Create the Python environment

On the Pi:

```bash
python3 -m venv ~/midi-env
~/midi-env/bin/pip install -r ~/requirements.txt
```

### 8. Test by hand

Plug in the nanoPAD and check it's visible:

```bash
aconnect -l
```

Then run the script and press a pad. You should see `Sent: midi/nanopad/<n> -> ON`:

```bash
set -a; source ~/midi-bridge.env; set +a
~/midi-env/bin/python ~/midi_to_mqtt.py
```

Stop it with Ctrl+C.

### 9. Install the boot service

```bash
sudo mv ~/midi-bridge.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now midi-bridge
systemctl status midi-bridge
```

Reboot once (`sudo reboot`) and confirm it came back up on its own.

## Day-to-day

```bash
systemctl status midi-bridge          # is it running?
journalctl -u midi-bridge -f          # live log (each press is printed)
sudo systemctl restart midi-bridge    # after editing the script
```

`Restart=always` with a 5-second delay means the service keeps retrying on
its own. That covers the broker not being reachable yet at boot and the
nanoPAD being unplugged (the script exits if no `nanoPAD` port is found).
It's normal to see `restart counter is at 1` after a reboot.

After editing the script here, copy it back over and restart:

```bash
scp midi_to_mqtt.py julien@midibridge.local:~ && ssh julien@midibridge.local sudo systemctl restart midi-bridge
```

## Configuration

Read from environment variables. The service loads them from
`~/midi-bridge.env` on the Pi; that file is git-ignored so your network
addresses stay out of the repo.

| Variable     | Default        | Meaning                                    |
| ------------ | -------------- | ------------------------------------------ |
| `MQTT_HOST`  | (required)     | Broker address: Home Assistant's IP or hostname |
| `MQTT_PORT`  | `1883`         | Broker port                                |
| `MQTT_TOPIC` | `midi/nanopad` | Prefix for all published topics            |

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
triggers:
  - trigger: mqtt
    options:
      topic: midi/nanopad/1
      payload: "ON"
```

## Pad mapping

As configured in Home Assistant (2026-12-14). All trigger on `ON` (press).

| CC  | Automation                                      | Does                                                   |
| --- | ----------------------------------------------- | ------------------------------------------------------ |
| 1   | Nanopad - Turn off All Lights on Button 1 press | `light.turn_off` → `light.all_lights`                  |
| 2   | NanoPad - Toggle office light                   | `light.toggle` → `light.h6076`                         |
| 3   | NanoPad - Toggle bar light                      | `light.toggle` → `light.wled`                          |
| 4–6 | _unused_                                        |                                                        |
| 7   | NanoPad - Bar Light preset Solid Orange         | `select.select_option` → `select.wled_preset` = `Solid orange` |
| 8   | NanoPad - Bar Light preset Cactus               | `scene.cactus_mode`                                    |
| 9   | _unused_                                        |                                                        |

### Bar Light (WLED) presets

Stored on the WLED controller and selected by name from Home Assistant:

| WLED preset    | Used by                           | Brightness | Effect / colours        |
| -------------- | --------------------------------- | ---------- | ----------------------- |
| `Cactus`       | `scene.cactus_mode` (CC 8)        | 200        | Palette: greens, yellow |
| `Solid orange` | automation directly (CC 7)        | 76         | Solid: orange           |

Names must match **exactly, including capitals**: Home Assistant silently
does nothing if the option doesn't match a preset name. If the WLED
controller is ever reset, recreate these presets (or restore a WLED backup)
with the same names.

### Adding a new Bar Light preset

1. In WLED, set the look, then **Presets → + Preset**, give it a name, keep
   "Include brightness, color palette and effects" ticked, and save.
2. In Home Assistant, add an automation on a free CC (no scene needed):

   ```yaml
   triggers:
     - trigger: mqtt
       options:
         topic: midi/nanopad/<cc>
         payload: "ON"
   actions:
     - action: select.select_option
       target:
         entity_id: select.wled_preset
       data:
         option: <exact preset name>
   ```

3. If the new preset isn't offered yet, reload the WLED integration
   (**Settings → Devices & services → WLED → ⋮ → Reload**).
4. Test with `journalctl -u midi-bridge -f` on the Pi while pressing the pad.
