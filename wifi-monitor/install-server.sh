#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST="/opt/amoeba-stb-monitor"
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
install -m 0644 "$ROOT/server/monitor_api.py" "$DEST/monitor_api.py"
install -m 0644 "$ROOT/systemd/amoeba-monitor-api.service" "/etc/systemd/system/${SERVICE}.service"

# Remove the token file created by earlier authenticated releases.
rm -f /etc/amoeba-monitor/api.env
rmdir /etc/amoeba-monitor 2>/dev/null || true

systemctl daemon-reload
systemctl enable "$SERVICE"
systemctl restart "$SERVICE"

echo
echo "Amoeba Monitor API installed without API keys or authentication."
echo "Test: curl http://127.0.0.1:8765/api/v1/status"
echo "Restrict TCP/8765 to your trusted LAN with your firewall."
echo "Do not expose TCP/8765 to the public internet."
