import os
import sqlite3
import threading
import time
from datetime import datetime, timedelta

from flask import Flask, jsonify, render_template
from pymodbus.client import ModbusTcpClient
import paho.mqtt.client as mqtt

app = Flask(__name__)
app.config["DATABASE"] = os.path.join(os.getcwd(), "data", "kaco.db")

INVERTER_HOST = os.environ.get("INVERTER_HOST", "192.168.1.100")
INVERTER_PORT = int(os.environ.get("INVERTER_PORT", 502))
POLL_INTERVAL = int(os.environ.get("POLL_INTERVAL", 15))
DATA_RETENTION_DAYS = int(os.environ.get("DATA_RETENTION_DAYS", 14))
MQTT_ENABLED = os.environ.get("MQTT_ENABLED", "false").lower() == "true"
MQTT_BROKER = os.environ.get("MQTT_BROKER", "localhost")
MQTT_PORT = int(os.environ.get("MQTT_PORT", 1883))
MQTT_USERNAME = os.environ.get("MQTT_USERNAME")
MQTT_PASSWORD = os.environ.get("MQTT_PASSWORD")
MQTT_TOPIC_PREFIX = os.environ.get("MQTT_TOPIC_PREFIX", "kaco")

LATEST = {
    "timestamp": None,
    "active_power": 0,
    "energy_today": 0,
    "energy_total": 0,
    "temperature": 0,
    "dc_voltage": 0,
    "ac_voltage": 0,
}

mqtt_client = None

REGISTER_MAP = {
    "active_power": 0,
    "energy_today": 1,
    "energy_total": 2,
    "temperature": 3,
    "dc_voltage": 4,
    "ac_voltage": 5,
}

SCALE_FACTORS = {
    "active_power": 1,
    "energy_today": 0.1,
    "energy_total": 0.1,
    "temperature": 0.1,
    "dc_voltage": 0.1,
    "ac_voltage": 0.1,
}


def get_db_connection():
    conn = sqlite3.connect(app.config["DATABASE"], check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS measurements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            active_power REAL,
            energy_today REAL,
            energy_total REAL,
            temperature REAL,
            dc_voltage REAL,
            ac_voltage REAL
        )
        """
    )
    conn.commit()
    conn.close()


def cleanup_old_data():
    conn = get_db_connection()
    cutoff = datetime.utcnow() - timedelta(days=DATA_RETENTION_DAYS)
    conn.execute(
        "DELETE FROM measurements WHERE timestamp < ?",
        (cutoff.isoformat(),),
    )
    conn.commit()
    conn.close()


def publish_mqtt(sensor, value):
    if not MQTT_ENABLED or mqtt_client is None:
        return
    topic = f"{MQTT_TOPIC_PREFIX}/{sensor}"
    mqtt_client.publish(topic, payload=value, retain=True)


def setup_mqtt():
    global mqtt_client
    if not MQTT_ENABLED:
        return
    mqtt_client = mqtt.Client()
    if MQTT_USERNAME:
        mqtt_client.username_pw_set(MQTT_USERNAME, MQTT_PASSWORD)
    mqtt_client.connect(MQTT_BROKER, MQTT_PORT)
    mqtt_client.loop_start()


def read_inverter():
    client = ModbusTcpClient(host=INVERTER_HOST, port=INVERTER_PORT)
    if not client.connect():
        app.logger.warning("Unable to connect to inverter at %s:%s", INVERTER_HOST, INVERTER_PORT)
        return None
    try:
        result = client.read_holding_registers(0, 6, unit=1)
        if result.isError():
            app.logger.warning("Modbus read error: %s", result)
            return None
        values = {}
        for name, register in REGISTER_MAP.items():
            raw = result.registers[register]
            values[name] = raw * SCALE_FACTORS.get(name, 1)
        values["timestamp"] = datetime.utcnow().isoformat()
        return values
    finally:
        client.close()


def save_measurement(measurement):
    conn = get_db_connection()
    conn.execute(
        "INSERT INTO measurements (timestamp, active_power, energy_today, energy_total, temperature, dc_voltage, ac_voltage) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            measurement["timestamp"],
            measurement["active_power"],
            measurement["energy_today"],
            measurement["energy_total"],
            measurement["temperature"],
            measurement["dc_voltage"],
            measurement["ac_voltage"],
        ),
    )
    conn.commit()
    conn.close()


def poll_loop():
    while True:
        measurement = read_inverter()
        if measurement:
            LATEST.update(measurement)
            save_measurement(measurement)
            for sensor in ["active_power", "energy_today", "energy_total", "temperature", "dc_voltage", "ac_voltage"]:
                publish_mqtt(sensor, measurement[sensor])
            cleanup_old_data()
        time.sleep(POLL_INTERVAL)


@app.route("/")
def index():
    return render_template("index.html", latest=LATEST)


@app.route("/api/stats")
def api_stats():
    return jsonify(LATEST)


@app.route("/api/history")
def api_history():
    conn = get_db_connection()
    cursor = conn.execute(
        "SELECT timestamp, active_power, energy_today, energy_total, temperature, dc_voltage, ac_voltage FROM measurements ORDER BY timestamp DESC LIMIT 288"
    )
    rows = [dict(row) for row in cursor.fetchall()][::-1]
    conn.close()
    return jsonify(rows)


def start_polling_thread():
    thread = threading.Thread(target=poll_loop, daemon=True)
    thread.start()


if __name__ == "__main__":
    init_db()
    setup_mqtt()
    start_polling_thread()
    app.run(host="0.0.0.0", port=5000)
