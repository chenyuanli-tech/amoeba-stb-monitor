#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST="/opt/amoeba-stb-monitor"
CONFIG_DIR="/etc/amoeba-monitor"
CONFIG_FILE="${CONFIG_DIR}/api.env"
SERVICE="amoeba-monitor-api"

if [[ $EUID -ne 0 ]]; then
  echo "Run with sudo: sudo bash install-server.sh"
  exit 1
fi

command -v python3 >/dev/null 2>&1 || {
  echo "Python 3 is required. Install it with: sudo apt-get install python3"
  exit 1
}

getent group amoeba-monitor >/dev/null || groupadd --system amoeba-monitor
id amoeba-monitor >/dev/null 2>&1 || useradd --system --gid amoeba-monitor --home-dir "$DEST" --no-create-home --shell /usr/sbin/nologin amoeba-monitor

install -d -m 0755 "$DEST"
install -d -m 0700 "$CONFIG_DIR"
install -m 0644 "$ROOT/server/monitor_api.py" "$DEST/monitor_api.py"
install -m 0644 "$ROOT/systemd/amoeba-monitor-api.service" "/etc/systemd/system/${SERVICE}.service"

if [[ ! -f "$CONFIG_FILE" ]]; then
  umask 077
  printf 'AMOEBA_API_TOKEN=%s\n' "$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')" > "$CONFIG_FILE"
elif ! grep -q '^AMOEBA_API_TOKEN=.' "$CONFIG_FILE"; then
  printf 'AMOEBA_API_TOKEN=%s\n' "$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')" >> "$CONFIG_FILE"
fi
chown root:root "$CONFIG_FILE"
chmod 0600 "$CONFIG_FILE"

systemctl daemon-reload
systemctl enable "$SERVICE"
systemctl restart "$SERVICE"

echo
echo "Amoeba Monitor API installed."
echo "Local test: curl -H \"Authorization: Bearer <TOKEN>\" http://127.0.0.1:8765/api/v1/status"
echo "Retrieve the generated token with: sudo cat $CONFIG_FILE"
echo "Copy that token into API_TOKEN in the ESP8266 firmware before flashing."
echo "Allow TCP/8765 only from your trusted LAN if a firewall is enabled."
