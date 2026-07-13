# KACO NT Photovoltaic Adapter

A Dockerized adapter for polling a KACO NT photovoltaic inverter, storing statistics, serving a web dashboard, and publishing sensor data for Home Assistant.

## Features

- Polls a KACO NT inverter via Modbus TCP
- Stores recent metrics in SQLite
- Website dashboard with live statistics and historical data
- Optional MQTT publishing for Home Assistant integration
- Docker and `docker-compose` support

## Quick start

1. Copy the example environment variables to `.env` or set them in `docker-compose.yml`.
2. Adjust `INVERTER_HOST` and `INVERTER_PORT` to your inverter.
3. Start the container:

```bash
docker compose up --build
```

4. Open the dashboard at `http://localhost:5000`.

## Environment variables

- `INVERTER_HOST` - KACO inverter hostname or IP
- `INVERTER_PORT` - Modbus TCP port (default 502)
- `POLL_INTERVAL` - Poll interval in seconds (default 15)
- `DATA_RETENTION_DAYS` - Number of days to keep history (default 14)
- `MQTT_ENABLED` - `true` or `false`
- `MQTT_BROKER` - MQTT broker hostname
- `MQTT_PORT` - MQTT broker port
- `MQTT_USERNAME` - MQTT username (optional)
- `MQTT_PASSWORD` - MQTT password (optional)
- `MQTT_TOPIC_PREFIX` - MQTT topic prefix (default `kaco`)

## Home Assistant

Use the included sample configuration in `homeassistant/sensors.yaml`.

### MQTT sensor example

```yaml
sensor:
  - platform: mqtt
    name: "KACO Active Power"
    state_topic: "kaco/active_power"
    unit_of_measurement: "W"

  - platform: mqtt
    name: "KACO Energy Today"
    state_topic: "kaco/energy_today"
    unit_of_measurement: "kWh"

  - platform: mqtt
    name: "KACO Total Energy"
    state_topic: "kaco/energy_total"
    unit_of_measurement: "kWh"

  - platform: mqtt
    name: "KACO Inverter Temperature"
    state_topic: "kaco/temperature"
    unit_of_measurement: "°C"
```

## Notes

The register mapping is configurable in the code and may need adjustment for your KACO NT firmware version.

If you need HTTP polling instead of Modbus, the project can be extended with a custom inverter adapter.
