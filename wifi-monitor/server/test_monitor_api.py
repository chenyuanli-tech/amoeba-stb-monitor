import importlib.util
import os
import unittest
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


class NetworkRateTests(unittest.TestCase):
    def setUp(self):
        monitor_api._prev_net.clear()

    @mock.patch("builtins.open")
    def test_first_sample_is_zero(self, open_mock):
        open_mock.side_effect = [
            mock.mock_open(read_data="1000").return_value,
            mock.mock_open(read_data="2000").return_value,
            mock.mock_open(read_data="up").return_value,
        ]
        with mock.patch.object(monitor_api, "INTERFACES", ["eth1"]):
            result = monitor_api.network_info(now=10.0)
        self.assertEqual(result["eth1"]["rx_mbps"], 0)
        self.assertEqual(result["eth1"]["tx_mbps"], 0)

    def test_cpu_percent_is_bounded(self):
        with mock.patch.object(monitor_api, "read_cpu", side_effect=[(100, 50), (200, 100)]):
            monitor_api._prev_cpu = None
            self.assertEqual(monitor_api.cpu_percent(), 0.0)
            value = monitor_api.cpu_percent()
            self.assertGreaterEqual(value, 0)
            self.assertLessEqual(value, 100)


if __name__ == "__main__":
    unittest.main()
