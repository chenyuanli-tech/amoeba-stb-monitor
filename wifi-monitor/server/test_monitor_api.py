import importlib.util
import io
import os
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.request import urlopen
from unittest import mock

MODULE_PATH = os.path.join(os.path.dirname(__file__), "monitor_api.py")
SPEC = importlib.util.spec_from_file_location("monitor_api", MODULE_PATH)
monitor_api = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(monitor_api)


class StorageInfoTests(unittest.TestCase):
    @mock.patch.object(monitor_api.os.path, "ismount", return_value=False)
    @mock.patch.object(monitor_api.os.path, "isdir", return_value=True)
    @mock.patch.object(monitor_api.shutil, "disk_usage")
    def test_unmounted_path_is_not_reported_as_storage(self, disk_usage, isdir, ismount):
        result = monitor_api.storage_info("/mnt/amoeba")
        self.assertFalse(result["online"])
        self.assertEqual(result["total_gb"], 0)
        disk_usage.assert_not_called()

    @mock.patch.object(monitor_api.os.path, "ismount", return_value=True)
    @mock.patch.object(monitor_api.os.path, "isdir", return_value=True)
    @mock.patch.object(monitor_api.shutil, "disk_usage")
    def test_mounted_path_reports_capacity(self, disk_usage, isdir, ismount):
        disk_usage.return_value = mock.Mock(total=10000000000, free=4000000000)
        result = monitor_api.storage_info("/mnt/amoeba")
        self.assertTrue(result["online"])
        self.assertEqual(result["used_gb"], 6.0)
        self.assertEqual(result["free_gb"], 4.0)


class MetricsTests(unittest.TestCase):
    def setUp(self):
        monitor_api._prev_net.clear()
        monitor_api._prev_cpu = None

    @mock.patch("builtins.open")
    def test_memory_parser_reads_meminfo(self, open_mock):
        open_mock.return_value.__enter__.return_value = io.StringIO(
            "MemTotal:       1024000 kB\nMemAvailable:    512000 kB\n"
        )
        result = monitor_api.memory_info()
        self.assertEqual(result["total_mb"], 1000)
        self.assertEqual(result["used_mb"], 500)
        self.assertEqual(result["percent"], 50.0)

    @mock.patch.object(monitor_api.glob, "glob", return_value=["/sys/class/thermal/thermal_zone0/temp"])
    @mock.patch("builtins.open")
    def test_temperature_reads_thermal_zone(self, open_mock, glob_mock):
        open_mock.return_value.__enter__.return_value = io.StringIO("40000\n")
        self.assertEqual(monitor_api.temperature(), 40.0)

    @mock.patch.object(monitor_api.glob, "glob", side_effect=[[], ["/sys/class/hwmon/hwmon0/temp1_input"]])
    @mock.patch("builtins.open")
    def test_temperature_falls_back_to_hwmon(self, open_mock, glob_mock):
        open_mock.return_value.__enter__.return_value = io.StringIO("42500\n")
        self.assertEqual(monitor_api.temperature(), 42.5)

    @mock.patch("builtins.open")
    def test_first_network_sample_is_zero(self, open_mock):
        values = {
            "/sys/class/net/eth1/statistics/rx_bytes": "1000",
            "/sys/class/net/eth1/statistics/tx_bytes": "2000",
            "/sys/class/net/eth1/operstate": "up",
        }
        open_mock.side_effect = lambda path, **kwargs: io.StringIO(values[path])
        with mock.patch.object(monitor_api, "INTERFACES", ["eth1"]):
            result = monitor_api.network_info(now=10.0)
        self.assertEqual(result["eth1"]["rx_mbps"], 0)
        self.assertEqual(result["eth1"]["tx_mbps"], 0)

    @mock.patch("builtins.open")
    def test_default_route_uses_lowest_metric(self, open_mock):
        route_table = (
            "Iface Destination Gateway Flags RefCnt Use Metric Mask\n"
            "eth0 00000000 0101A8C0 0003 0 0 200 00000000\n"
            "eth1 00000000 0101A8C0 0003 0 0 100 00000000\n"
        )
        open_mock.return_value.__enter__.return_value = io.StringIO(route_table)
        self.assertEqual(monitor_api.default_route_interface(), "eth1")

    def test_primary_interface_prefers_kernel_default_route(self):
        network = {
            "eth0": {"state": "up"},
            "eth1": {"state": "up"},
        }
        with mock.patch.object(monitor_api, "default_route_interface", return_value="eth0"):
            self.assertEqual(monitor_api.primary_interface(network), "eth0")

    def test_primary_interface_falls_back_to_active_ethernet(self):
        network = {
            "eth0": {"state": "up"},
            "eth1": {"state": "missing"},
        }
        with mock.patch.object(monitor_api, "default_route_interface", return_value=None):
            self.assertEqual(monitor_api.primary_interface(network), "eth0")

    def test_cpu_percent_is_bounded(self):
        with mock.patch.object(monitor_api, "read_cpu", side_effect=[(100, 50), (200, 100)]):
            self.assertEqual(monitor_api.cpu_percent(), 0.0)
            value = monitor_api.cpu_percent()
            self.assertGreaterEqual(value, 0)
            self.assertLessEqual(value, 100)


class UnauthenticatedApiTests(unittest.TestCase):
    def test_status_endpoint_is_accessible_without_credentials(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), monitor_api.Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        payload = {"device": "test", "temperature_c": 40.0}
        thread.start()
        try:
            with mock.patch.object(monitor_api, "snapshot", return_value=payload):
                with urlopen(f"http://127.0.0.1:{server.server_port}/api/v1/status") as response:
                    self.assertEqual(response.status, 200)
                    self.assertIn('"temperature_c":40.0', response.read().decode())
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
