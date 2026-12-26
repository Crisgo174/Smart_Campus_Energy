"""MQTT adapter for optional real IoT sensor ingestion.

Expected JSON topic payload fields: device_id, building, room, timestamp,
temperature_c, humidity_pct, occupancy_count, lighting_lux, power_kw,
equipment_status. Configure MQTT_* variables and install paho-mqtt.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any

REQUIRED_NUMERIC = ("temperature_c", "power_kw")


def validate_reading(payload: dict[str, Any]) -> dict[str, Any]:
    device = str(payload.get("device_id", "")).strip()
    if not device or len(device) > 80:
        raise ValueError("A valid device_id is required.")
    result = dict(payload)
    result["device_id"] = device
    for field in REQUIRED_NUMERIC:
        value = float(payload[field])
        if not (-50 <= value <= 80 if field == "temperature_c" else 0 <= value <= 10000):
            raise ValueError(f"{field} is outside the accepted range.")
        result[field] = value
    result["timestamp"] = str(payload.get("timestamp") or datetime.now(timezone.utc).isoformat())
    result["equipment_status"] = str(payload.get("equipment_status", "unknown"))[:40]
    return result


def mqtt_config() -> dict[str, str] | None:
    keys = {"host": "MQTT_HOST", "port": "MQTT_PORT", "topic": "MQTT_TOPIC",
            "username": "MQTT_USERNAME", "password": "MQTT_PASSWORD"}
    host = os.getenv(keys["host"], "")
    if not host:
        return None
    return {name: os.getenv(env, "") for name, env in keys.items()} | {"host": host}


def create_subscriber(on_reading):
    """Create a TLS-enabled Paho subscriber; caller owns its lifecycle."""
    config = mqtt_config()
    if not config:
        raise RuntimeError("MQTT_HOST is not configured.")
    try:
        import paho.mqtt.client as mqtt
    except ImportError as exc:
        raise RuntimeError("Install paho-mqtt to enable MQTT ingestion.") from exc

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    if config["username"]:
        client.username_pw_set(config["username"], config["password"])
    client.tls_set()  # certificate validation enabled by default

    def connected(client, userdata, flags, reason_code, properties):
        if reason_code == 0:
            client.subscribe(config["topic"] or "campus/+/+/telemetry", qos=1)

    def received(client, userdata, message):
        try:
            payload = json.loads(message.payload.decode("utf-8"))
            on_reading(validate_reading(payload))
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
            return  # malformed/untrusted messages are discarded

    client.on_connect = connected
    client.on_message = received
    client.connect(config["host"], int(config["port"] or 8883), keepalive=45)
    return client
