# Amoeba STB Monitor — ZTE B860H V1

## Recommended: Wi-Fi OLED monitor (NodeMCU V3 + SSD1306)

Use [wifi-monitor](wifi-monitor/README.md) for the NodeMCU V3 / SSD1306 implementation. ESP8266 reads metrics from the Armbian HTTP API over the trusted LAN and refreshes every 2 seconds. OLED pages rotate every 30 seconds or advance immediately with a pushbutton between D5 and GND.

Quick start:
1. Copy the repository to the STB.
2. Run `sudo bash wifi-monitor/install-server.sh`.
3. Copy `wifi-monitor/arduino/amoeba_stb_oled/amoeba_config.h.example` to `amoeba_config.h` in the same folder.
4. SSID is preconfigured as `Amoeba`; set the Wi-Fi password and current STB API URL.
5. Open the sketch in Arduino IDE, select NodeMCU 1.0 (ESP-12E Module), Verify, then Upload.

The local API uses no API key or authentication. It discovers network interfaces and selects the kernel default-route interface for throughput. Restrict TCP 8765 to the trusted LAN; never expose it to the public internet.

## Legacy experimental DTB path

The DTB patch below is an older experimental direct-I2C approach for an SH1106 OLED. It is separate from, and not required by, the recommended Wi-Fi SSD1306 implementation.

Experimental Armbian DTB patch to enable Meson GXL I2C_A for an SH1106 OLED.

## Build target
- Board: ZTE B860H V1 / Meson GXL S905X
- Kernel target: Ophub 6.12.114
- DTB: meson-gxl-s905x-b860h.dtb
- I2C_A SDA: GPIODV_24 (also UART_B TX)
- I2C_A SCL: GPIODV_25 (also UART_B RX)
- I2C clock: 100 kHz

## GitHub Actions
Run **Actions → Build Amoeba B860H I2C DTB → Run workflow**. On success, a prerelease is published with `amoeba-b860h-i2c-installer.zip`.

## Install from the STB
Only after a successful build and after verifying the physical board routing:

```bash
sudo apt-get update
sudo apt-get install -y curl unzip
curl -fL https://github.com/chenyuanli-tech/amoeba-stb-monitor/releases/latest/download/amoeba-b860h-i2c-installer.zip -o /tmp/amoeba-dtb.zip
mkdir -p /tmp/amoeba-dtb && unzip -o /tmp/amoeba-dtb.zip -d /tmp/amoeba-dtb
sudo bash /tmp/amoeba-dtb/install-amoeba-dtb.sh
```

Rollback:

```bash
sudo bash /tmp/amoeba-dtb/rollback-amoeba-dtb.sh
```

The installer backs up the existing DTB and does not reboot automatically.

## Safety
The SoC pinmux mapping is verified in the Ophub Linux source. It does **not** prove that the B860H board's X2 TTL connector is routed to these SoC pads. Do not wire OLED or reboot into the modified DTB until PCB routing, 3.3 V logic compatibility, and recovery method are verified.

## Kernel version caveat
The workflow requests exactly `6.12.114` and does not auto-select a newer kernel. If Ophub no longer exposes that source revision, the build must fail rather than silently building against a different version. Inspect the generated package before installation.
