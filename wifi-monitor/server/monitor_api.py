#!/usr/bin/env python3
"""Amoeba STB Monitor API for trusted local networks; no authentication."""
import glob
import json
import os
import re
import shutil
import socket
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = os.getenv("AMOEBA_API_HOST", "0.0.0.0")
PORT = int(os.getenv("AMOEBA_API_PORT", "8765"))
STORAGE_PATH = os.getenv("AMOEBA_STORAGE_PATH", "/mnt/amoeba")
INTERFACES_SETTING = os.getenv("AMOEBA_INTERFACES", "auto").strip()
INTERFACES = None if INTERFACES_SETTING.lower() == "auto" else [item.strip() for item in INTERFACES_SETTING.split(",") if item.strip()]
_metrics_lock = threading.Lock()
_prev_cpu = None
_prev_net = {}


def read_cpu():
    with open("/proc/stat", encoding="ascii") as stream:
        values = [int(value) for value in stream.readline().split()[1:]]
    idle = values[3] + (values[4] if len(values) > 4 else 0)
    return sum(values[:8]), idle


def cpu_percent():
    global _prev_cpu
    current = read_cpu()
    result = 0.0
    if _prev_cpu is not None:
        total_delta = current[0] - _prev_cpu[0]
        idle_delta = current[1] - _prev_cpu[1]
        if total_delta > 0:
            result = max(0.0, min(100.0, (total_delta - idle_delta) * 100.0 / total_delta))
    _prev_cpu = current
    return round(result, 1)


def memory_info():
    values = {}
    with open("/proc/meminfo", encoding="ascii") as stream:
        for line in stream:
            match = re.match(r"^(MemTotal|MemAvailable):\s+(\d+)", line)
            if match:
                values[match.group(1)] = int(match.group(2)) * 1024
    total = values.get("MemTotal", 0)
    used = max(0, total - values.get("MemAvailable", 0))
    return {
        "total_mb": round(total / 1048576),
        "used_mb": round(used / 1048576),
        "percent": round(used * 100 / total, 1) if total else 0,
    }


def temperature():
    paths = sorted(glob.glob("/sys/class/thermal/thermal_zone*/temp"))
    paths += sorted(glob.glob("/sys/class/hwmon/hwmon*/temp*_input"))
    readings = []
    for path in paths:
        try:
            with open(path, encoding="ascii") as stream:
                raw = int(stream.read().strip())
            if 1000 <= raw <= 150000:
                readings.append(raw / 1000)
        except (OSError, ValueError):
            continue
    return round(max(readings), 1) if readings else None


def available_interfaces():
    if INTERFACES is not None:
        return INTERFACES
    return sorted(
        os.path.basename(path)
        for path in glob.glob("/sys/class/net/*")
        if os.path.basename(path) != "lo"
    )


def default_route_interface():
    """Return the interface selected by the kernel's lowest-metric IPv4 default route."""
    candidates = []
    try:
        with open("/proc/net/route", encoding="ascii") as stream:
            next(stream, None)
            for line in stream:
                fields = line.split()
                if len(fields) < 7:
                    continue
                interface, destination, _gateway, flags, _ref, _use, metric = fields[:7]
                if destination == "00000000" and int(flags, 16) & 0x1:
                    candidates.append((int(metric), interface))
    except (OSError, ValueError):
        pass
    return min(candidates)[1] if candidates else None


def network_info(now=None):
    current_time = time.monotonic() if now is None else now
    result = {}
    for interface in available_interfaces():
        base = f"/sys/class/net/{interface}"
        try:
            with open(base + "/statistics/rx_bytes", encoding="ascii") as stream:
                rx = int(stream.read())
            with open(base + "/statistics/tx_bytes", encoding="ascii") as stream:
                tx = int(stream.read())
            with open(base + "/operstate", encoding="ascii") as stream:
                state = stream.read().strip()
            previous = _prev_net.get(interface)
            rx_mbps = tx_mbps = 0.0
            if previous is not None:
                old_rx, old_tx, old_time = previous
                elapsed = current_time - old_time
                if elapsed > 0:
                    rx_mbps = max(0, rx - old_rx) * 8 / elapsed / 1_000_000
                    tx_mbps = max(0, tx - old_tx) * 8 / elapsed / 1_000_000
            _prev_net[interface] = (rx, tx, current_time)
            result[interface] = {"state": state, "rx_mbps": round(rx_mbps, 2), "tx_mbps": round(tx_mbps, 2)}
        except (OSError, ValueError):
            _prev_net.pop(interface, None)
            result[interface] = {"state": "missing", "rx_mbps": 0, "tx_mbps": 0}
    return result


def storage_info(path=None):
    mount_path = STORAGE_PATH if path is None else path
    is_mounted = os.path.isdir(mount_path) and os.path.ismount(mount_path)
    disk = shutil.disk_usage(mount_path) if is_mounted else None
    total = disk.total if disk else 0
    used = total - disk.free if disk else 0
    return {
        "path": mount_path,
        "online": disk is not None,
        "total_gb": round(total / 1e9, 1) if disk else 0,
        "used_gb": round(used / 1e9, 1) if disk else 0,
        "free_gb": round(disk.free / 1e9, 1) if disk else 0,
        "percent": round(used * 100 / total, 1) if disk and total else 0,
    }


def service_state(name):
    try:
        process = subprocess.run(["systemctl", "is-active", name], capture_output=True, text=True, timeout=1, check=False)
        return process.stdout.strip() or "unknown"
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"


def host_ip():
    try:
        connection = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            connection.connect(("1.1.1.1", 80))
            return connection.getsockname()[0]
        finally:
            connection.close()
    except OSError:
        return "unavailable"


def primary_interface(network):
    route_interface = default_route_interface()
    if route_interface in network:
        return route_interface
    active = [name for name, values in network.items() if values.get("state") == "up"]
    for preferred in ("eth1", "eth0"):
        if preferred in active:
            return preferred
    return active[0] if active else None


def snapshot():
    try:
        with open("/proc/uptime", encoding="ascii") as stream:
            uptime = int(float(stream.read().split()[0]))
    except (OSError, ValueError, IndexError):
        uptime = 0
    with _metrics_lock:
        cpu = cpu_percent()
        network = network_info()
    return {
        "device": "ZTE B860H V1",
        "hostname": socket.gethostname(),
        "ip": host_ip(),
        "uptime_seconds": uptime,
        "cpu_percent": cpu,
        "temperature_c": temperature(),
        "memory": memory_info(),
        "storage": storage_info(),
        "network": network,
        "primary_interface": primary_interface(network),
        "services": {"ssh": service_state("ssh"), "network_manager": service_state("NetworkManager")},
        "timestamp": int(time.time()),
    }


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health", "/api/v1/status"):
            self.send_error(404)
            return
        try:
            body = json.dumps(snapshot(), separators=(",", ":")).encode()
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            self.send_error(500, "Unable to collect system metrics")
            print(f"Snapshot error: {error}", flush=True)
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print("%s - %s" % (self.address_string(), fmt % args), flush=True)


if __name__ == "__main__":
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    server.daemon_threads = True
    print(f"Amoeba Monitor API listening on {HOST}:{PORT} (no authentication)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
