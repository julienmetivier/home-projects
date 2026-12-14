import os
import time
import mido
import paho.mqtt.client as mqtt

# Broker address comes from the environment (see midi-bridge.env.example),
# so it never ends up in git.
MQTT_HOST = os.environ.get("MQTT_HOST")
if not MQTT_HOST:
    raise SystemExit("MQTT_HOST is not set (see midi-bridge.env.example)")
MQTT_PORT = int(os.environ.get("MQTT_PORT", "1883"))
MQTT_TOPIC = os.environ.get("MQTT_TOPIC", "midi/nanopad")

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
client.connect(MQTT_HOST, MQTT_PORT)
client.loop_start()

print("MQTT connected.")

ports = mido.get_input_names()
print("Available MIDI ports:", ports)

# Pick the nanoPAD explicitly
port_name = [p for p in ports if "nanoPAD" in p][0]
print("Using MIDI device:", port_name)

last_state = {}

with mido.open_input(port_name) as inport:
    for msg in inport:
        if msg.type == "control_change":
            control = msg.control
            value = msg.value

            is_pressed = value > 0

            # Only send on state change
            if last_state.get(control) != is_pressed:
                last_state[control] = is_pressed

                topic = f"{MQTT_TOPIC}/{control}"
                payload = "ON" if is_pressed else "OFF"

                client.publish(topic, payload)
                print(f"Sent: {topic} -> {payload}")
