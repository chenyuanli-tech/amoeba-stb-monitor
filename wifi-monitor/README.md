# Amoeba STB Mini Monitor — Wi-Fi OLED

Wi-Fi monitor for ZTE B860H V1 running Armbian. The ESP8266 drives the SSD1306 OLED locally; the STB exposes metrics over the LAN. No STB GPIO/I2C pins or DTB changes are required.

## Hardware

| OLED SSD1306 | NodeMCU V3 |
|---|---|
| VCC | 3V3 |
| GND | GND |
| SCL | D1 / GPIO5 |
| SDA | D2 / GPIO4 |

Default I2C address: 0x3C (some modules use 0x3D).

## Install API on Armbian

Copy this `wifi-monitor` directory to the STB, then run:

    cd wifi-monitor
    sudo bash install-server.sh

The installer creates a random bearer token at `/etc/amoeba-monitor/api.env`, configures the systemd service, and starts the API. Retrieve the token:

    sudo cat /etc/amoeba-monitor/api.env

Keep this token private. Paste its value (without `AMOEBA_API_TOKEN=`) into `AMOEBA_API_TOKEN` in the local `amoeba_config.h` file before flashing. Never commit that file.

Service listens on TCP port 8765. Endpoint:

    http://192.168.1.14:8765/api/v1/status

Python 3 standard library only. Metrics: CPU, RAM, thermal-zone temperature, storage at `/mnt/amoeba`, eth0/eth1 throughput and link state, IP, uptime, SSH and NetworkManager service state. Storage is reported online only when the configured path is an actual mount point.

If UFW is enabled, permit only the trusted LAN, for example:

    sudo ufw allow from 192.168.1.0/24 to any port 8765 proto tcp

Do not expose port 8765 to the public internet. The API requires bearer-token authentication on every endpoint.

## Flash NodeMCU

A standalone Arduino IDE sketch is available at [`arduino/amoeba_stb_oled`](arduino/amoeba_stb_oled/README.md). Follow that guide to create the private `amoeba_config.h`, install the ESP8266 board package and libraries, select **NodeMCU 1.0 (ESP-12E Module)**, verify, and upload. This sketch folder is structured to open directly in Arduino IDE.

Default API URL uses 192.168.1.14. Polling interval is 2 seconds; SYSTEM, NETWORK, and STATUS pages rotate every 5 seconds. SYSTEM shows CPU and RAM; NETWORK shows only the STB IP, UP (upload), and DOWN (download). Storage and temperature are not displayed on the OLED. Firmware retries Wi-Fi automatically and marks API data offline when a request fails.

## Test

    curl -H "Authorization: Bearer YOUR_TOKEN" http://127.0.0.1:8765/api/v1/status

The first network-rate sample is zero because it establishes the counter baseline. eth1 is shown as the primary WAN rate.

## Tests

Run the standard-library test suite from the repository root:

    python3 -m unittest discover -s wifi-monitor/server -p 'test_*.py'
