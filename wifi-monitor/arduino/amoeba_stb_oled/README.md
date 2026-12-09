# Amoeba STB OLED Monitor — Arduino IDE sketch

This folder is a standalone Arduino IDE sketch for ESP8266 NodeMCU V3 + SSD1306 128x64.

## 1. Prepare configuration

1. Copy `amoeba_config.h.example` in this folder.
2. Rename the copy to `amoeba_config.h`.
3. Open `amoeba_config.h` and set:
   - `AMOEBA_WIFI_SSID`: your 2.4 GHz Wi-Fi network name.
   - `AMOEBA_WIFI_PASSWORD`: Wi-Fi password.
   - `AMOEBA_API_URL`: STB API URL. Default: `http://192.168.1.14:8765/api/v1/status`.
   - `AMOEBA_API_TOKEN`: value of `AMOEBA_API_TOKEN` from `sudo cat /etc/amoeba-monitor/api.env` on the STB, without the variable name.
4. Keep `amoeba_config.h` private. It is excluded by `.gitignore`.

The ESP8266 and STB must be on the same LAN. Use a 2.4 GHz Wi-Fi SSID; ESP8266 does not support 5 GHz Wi-Fi.

## 2. Install Arduino IDE dependencies

In Arduino IDE:

1. Open **File → Preferences**.
2. Add this URL to **Additional Boards Manager URLs**:
   `https://arduino.esp8266.com/stable/package_esp8266com_index.json`
3. Open **Tools → Board → Boards Manager**, search for **esp8266**, and install **ESP8266 by ESP8266 Community**.
4. Open **Sketch → Include Library → Manage Libraries** and install:
   - **Adafruit GFX Library**
   - **Adafruit SSD1306**
   - **ArduinoJson** (version 6 or 7)

## 3. Wire the OLED

| SSD1306 | NodeMCU V3 |
|---|---|
| VCC | 3V3 |
| GND | GND |
| SCL | D1 / GPIO5 |
| SDA | D2 / GPIO4 |

Default I2C address is 0x3C. Some OLED modules use 0x3D; if yours does, change `OLED_ADDR` in the sketch.

## 4. OLED pages

The display rotates through three pages every 5 seconds and refreshes API data every 2 seconds:

- **SYSTEM:** CPU usage, RAM usage, and STB temperature in Celsius.
- **NETWORK:** STB IP address, UP (upload rate), and DOWN (download rate) for `eth1`.
- **STATUS:** API connection, Wi-Fi connection, STB uptime, and NodeMCU IP.

There is no STORAGE page. Temperature is read from the API field `temperature_c`.

## 5. Open and flash

1. Open `amoeba_stb_oled.ino` from this folder.
2. Select **Tools → Board → ESP8266 Boards → NodeMCU 1.0 (ESP-12E Module)**.
3. Select the correct USB/COM port.
4. Recommended initial settings: **Upload Speed 115200**, **Flash Size 4MB (FS:2MB OTA:~1019KB)** if available.
5. Click **Verify** first, then **Upload**.

If the serial monitor is used, set it to **115200 baud**.

## 6. Temperature troubleshooting

The API reads Linux thermal-zone sensors first and hwmon sensors as a fallback. To inspect the STB sensor directly, run:

```bash
cat /sys/class/thermal/thermal_zone*/temp
```

A value such as `40000` means 40.0 °C. If no thermal-zone file is available, inspect:

```bash
for f in /sys/class/hwmon/hwmon*/temp*_input; do [ -r "$f" ] && echo "$f: $(cat "$f")"; done
```

If the API returns `"temperature_c": null`, the sensor is not being exposed through those sysfs paths or is not readable by the service.

Before troubleshooting the OLED, confirm the API is reachable from another device on the same LAN and the token is current. Do not expose port 8765 to the public internet.
