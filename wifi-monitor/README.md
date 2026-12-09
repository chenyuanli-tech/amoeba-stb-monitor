# Amoeba STB Mini Monitor — Wi-Fi OLED

Monitor ZTE B860H V1 running Armbian. NodeMCU V3 drives SSD1306 over I2C and reads metrics over the local network. No STB GPIO or DTB changes are required.

## Hardware

| Connection | NodeMCU V3 |
|---|---|
| OLED VCC | 3V3 |
| OLED GND | GND |
| OLED SCL | D1 / GPIO5 |
| OLED SDA | D2 / GPIO4 |
| Pushbutton leg 1 | D5 / GPIO14 |
| Pushbutton leg 2 | GND |

Use a normally-open momentary button. Firmware uses the internal pull-up on D5.

## Install API on Armbian

From the repository directory on the STB:

```bash
git pull origin feature/wifi-ssd1306-monitor
sudo bash wifi-monitor/install-server.sh
```

The installer updates the API and systemd service, and removes the old `/etc/amoeba-monitor/api.env` token file.

API endpoint (replace the address if the STB IP changes):

```text
http://192.168.1.11:8765/api/v1/status
```

Test locally without credentials:

```bash
curl http://127.0.0.1:8765/api/v1/status
```

Metrics: CPU, RAM, temperature, storage, network throughput and link state for detected interfaces, selected default-route interface, IP, uptime, SSH and NetworkManager service state. The API automatically discovers interfaces and selects the kernel default-route interface; set `AMOEBA_INTERFACES=eth0,eth1` only to override discovery.

## Security

There is no API key or authentication. Any device that can reach TCP port 8765 can read system metrics. Keep the API on a trusted private LAN, do not expose it to the internet or configure router port forwarding, and restrict access with a firewall. Example for 192.168.1.0/24:

```bash
sudo ufw allow from 192.168.1.0/24 to any port 8765 proto tcp
```

## Flash NodeMCU

Open `arduino/amoeba_stb_oled/amoeba_stb_oled.ino`. Copy `amoeba_config.h.example` to `amoeba_config.h`; SSID is set to `Amoeba`, fill in its Wi-Fi password and the current STB API URL. No API token is needed.

Install ESP8266 board package, Adafruit GFX, Adafruit SSD1306, and ArduinoJson. Select NodeMCU 1.0 (ESP-12E Module), Verify, then Upload.

OLED pages: SYSTEM (CPU/RAM/temperature), NETWORK (selected interface, IP, UP/DOWN), STATUS. Pages rotate every 30 seconds or advance immediately when D5 is pressed. API metrics refresh every 2 seconds.

## Tests

```bash
python3 -m unittest discover -s wifi-monitor/server -p 'test_*.py'
```
