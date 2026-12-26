import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))

import tui_wifi as wifi  # noqa: E402


class ParserTests(unittest.TestCase):
    def test_split_terse_escapes(self):
        self.assertEqual(wifi.split_terse(r"*:My\:Net:42:WPA1 WPA2"),
                         ["*", "My:Net", "42", "WPA1 WPA2"])
        self.assertEqual(wifi.split_terse(r"a\\b:c"), ["a\\b", "c"])

    def test_parse_wifi_list_dedupes_and_sorts_fields(self):
        text = "\n".join([
            " :Cafe:20:WPA2",
            "*:Home:55:WPA1 WPA2",
            " :Home:70:WPA2",
            " :OpenNet:80:",
            " :--:10:WPA2",
        ])
        networks = wifi.parse_wifi_list(text)
        by_ssid = {n["ssid"]: n for n in networks}
        self.assertNotIn("--", by_ssid)
        self.assertTrue(by_ssid["Home"]["in_use"])
        self.assertEqual(by_ssid["Home"]["signal"], 55)
        self.assertEqual(by_ssid["Home"]["security"], "WPA1 WPA2")
        self.assertEqual(by_ssid["OpenNet"]["security"], "")
        self.assertEqual(len(networks), 3)

    def test_parse_connections_filters_wifi(self):
        text = "\n".join([
            "Home:uuid-1:802-11-wireless:wlan0",
            "Work:uuid-2:802-11-wireless:",
            "eth:uuid-3:802-3-ethernet:",
            "lo:uuid-4:loopback:lo",
        ])
        profiles = wifi.parse_connection_list(text)
        self.assertEqual([p["uuid"] for p in profiles], ["uuid-1", "uuid-2"])
        self.assertEqual(profiles[1]["device"], "")

    def test_build_entries_merges_profiles(self):
        networks = [
            {"ssid": "Home", "signal": 70, "security": "WPA2", "in_use": True},
            {"ssid": "Cafe", "signal": 30, "security": "", "in_use": False},
        ]
        profiles = [
            {"name": "Home", "uuid": "u1", "ssid": "Home",
             "key_mgmt": "wpa-psk", "autoconnect": True},
            {"name": "Cafe-Profile", "uuid": "u2", "ssid": "Cafe",
             "key_mgmt": "", "autoconnect": False},
            {"name": "Old", "uuid": "u3", "ssid": "OldNet",
             "key_mgmt": "wpa-psk", "autoconnect": True},
        ]
        entries = wifi.build_entries(networks, profiles, "Home")
        self.assertEqual([e["ssid"] for e in entries], ["Home", "Cafe", "OldNet"])
        home, cafe, old = entries
        self.assertTrue(home["in_use"] and home["saved"])
        self.assertEqual(home["uuid"], "u1")
        self.assertEqual(cafe["name"], "Cafe-Profile")
        self.assertFalse(cafe["autoconnect"])
        self.assertTrue(old["saved_only"])
        self.assertIsNone(old["signal"])
        self.assertEqual(old["security"], "wpa-psk")

    def test_collect_state(self):
        calls = []

        def fake_run(args, timeout=15):
            calls.append(list(args))
            key = " ".join(args)
            if args == ["radio", "wifi"]:
                return 0, "enabled\n", ""
            if key == "-t -f DEVICE,TYPE,STATE,CONNECTION device status":
                return 0, "wlan0:wifi:connected:Home\neth0:ethernet:unavailable:\n", ""
            if key.startswith("-t -f IP4.ADDRESS device show wlan0"):
                return 0, "IP4.ADDRESS[1]:192.168.1.20/24\n", ""
            if "device wifi list" in key:
                return 0, "*:Home:66:WPA2\n :Cafe:44:WPA2\n", ""
            if key.startswith("-t -f NAME,UUID,TYPE,DEVICE connection show"):
                return 0, "Home:u1:802-11-wireless:wlan0\nCafe:u2:802-11-wireless:\nOld:u3:802-11-wireless:\n", ""
            if "connection show uuid u1" in key:
                return 0, "802-11-wireless.ssid:Home\n802-11-wireless-security.key-mgmt:wpa-psk\nconnection.autoconnect:yes\n", ""
            if "connection show uuid u2" in key:
                return 0, "802-11-wireless.ssid:Cafe\n802-11-wireless-security.key-mgmt:wpa-psk\nconnection.autoconnect:no\n", ""
            if "connection show uuid u3" in key:
                return 0, "802-11-wireless.ssid:Old\n802-11-wireless-security.key-mgmt:wpa-psk\nconnection.autoconnect:yes\n", ""
            return 0, "", ""

        original_run = wifi._run
        original_have = wifi.have_nmcli
        wifi._run = fake_run
        wifi.have_nmcli = lambda: True
        try:
            state = wifi.collect_state(rescan=True)
        finally:
            wifi._run = original_run
            wifi.have_nmcli = original_have
        self.assertTrue(state["ok"] and state["radio"])
        self.assertEqual(state["device"], "wlan0")
        self.assertEqual(state["connection"], "Home")
        self.assertEqual(state["ip"], "192.168.1.20")
        self.assertEqual([e["ssid"] for e in state["entries"]], ["Home", "Cafe", "Old"])
        self.assertTrue(any("device wifi rescan" in " ".join(c) for c in calls))

    def test_operations_build_nmcli_args(self):
        calls = []

        def fake_run(args, timeout=15):
            calls.append(list(args))
            return 0, "", ""

        original_run = wifi._run
        wifi._run = fake_run
        try:
            self.assertEqual(wifi.connect_network("Cafe", "", "secret"), (True, ""))
            self.assertEqual(wifi.connect_network("Home", "u1"), (True, ""))
            self.assertEqual(wifi.modify_connection("u1", "Home", "Home",
                                                    "newpass", False), (True, ""))
            self.assertEqual(wifi.modify_connection("u1", "Home", "Home",
                                                    "", True), (True, ""))
            self.assertEqual(wifi.disconnect_device("wlan0"), (True, ""))
            self.assertEqual(wifi.delete_connection("u1"), (True, ""))
            self.assertEqual(wifi.set_radio(False), (True, ""))
        finally:
            wifi._run = original_run
        self.assertIn("password", calls[0])
        self.assertIn("secret", calls[0])
        self.assertEqual(calls[1][-2:], ["uuid", "u1"])
        self.assertIn("802-11-wireless-security.psk", calls[2])
        self.assertIn("newpass", calls[2])
        self.assertNotIn("802-11-wireless-security.psk", calls[3])
        self.assertEqual(calls[4][-2:], ["disconnect", "wlan0"])
        self.assertEqual(calls[5][-2:], ["uuid", "u1"])
        self.assertEqual(calls[6][-1], "off")


if __name__ == "__main__":
    unittest.main()
