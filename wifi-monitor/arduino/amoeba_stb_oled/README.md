# Amoeba STB OLED Monitor — Arduino IDE sketch

Standalone Arduino IDE firmware for NodeMCU V3 (ESP8266) + SSD1306 128x64.

## Wi-Fi configuration

1. Copy `amoeba_config.h.example` to `amoeba_config.h` in this folder.
2. SSID is preconfigured as `Amoeba`; set `AMOEBA_WIFI_PASSWORD` to that 2.4 GHz network's password.
3. Set `AMOEBA_API_URL` to the STB's current address, e.g. `http://192.168.1.11:8765/api/v1/status`.
4. No API token or Authorization header is required. Keep the local Wi-Fi password private; `amoeba_config.h` is ignored by Git.

## Arduino dependencies

Install ESP8266 by ESP8266 Community using this Boards Manager URL:
`https://arduino.esp8266.com/stable/package_esp8266com_index.json`

Install libraries: Adafruit GFX Library, Adafruit SSD1306, and ArduinoJson (v6 or v7).

## OLED and button wiring

| NodeMCU V3 | Connection |
|---|---|
| 3V3 | OLED VCC |
| GND | OLED GND and one button leg |
| D1 / GPIO5 | OLED SCL |
| D2 / GPIO4 | OLED SDA |
| D5 / GPIO14 | Other button leg |

Use a normally-open momentary pushbutton between D5 and GND. The firmware configures D5 as `INPUT_PULLUP`, so no external resistor is needed. D5 is separate from the OLED I2C pins. See the [ESP8266 GPIO reference](https://arduino-esp8266.readthedocs.io/en/latest/reference.html) and [Arduino button debounce guidance](https://docs.arduino.cc/built-in-examples/digital/Debounce/).

## Display pages

- SYSTEM: CPU, RAM, temperature.
- NETWORK: selected default-route interface, STB IP, UP (upload), DOWN (download). The API discovers interfaces automatically; it does not assume eth1 exists.
- STATUS: API, Wi-Fi, uptime, NodeMCU IP.

Pages rotate automatically every **30 seconds**. Press the D5 button to advance immediately. Button input is debounced. API data refreshes every 2 seconds.

## Build and flash

Open `amoeba_stb_oled.ino`, select **NodeMCU 1.0 (ESP-12E Module)** and the correct COM port, then click Verify and Upload. Serial Monitor: 115200 baud.

## STB API

Install/update on Armbian from the repository root:

```bash
git pull origin feature/wifi-ssd1306-monitor
sudo bash wifi-monitor/install-server.sh
curl http://127.0.0.1:8765/api/v1/status
```

The API has no authentication. Any device that can reach TCP 8765 can read system metrics. Keep it on a trusted LAN, do not configure port forwarding, and restrict the port with a firewall where possible. Example for 192.168.1.0/24:

```bash
sudo ufw allow from 192.168.1.0/24 to any port 8765 proto tcp
```
