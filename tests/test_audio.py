import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))

import tui_audio as audio  # noqa: E402


STATUS = """PipeWire 'pipewire-0'
Audio
 ├─ Devices:
 │      64. Built-in Audio                      [alsa]
 ├─ Sinks:
 │  *   54. GA106 High Definition Audio Controller Pro 9 [vol: 1.00]
 │      71. MSI PRO MP251 (24.5" Monitor)       [vol: 0.50]
 ├─ Sources:
 │  *   74. Built-in Audio Analog Stereo        [vol: 0.31]
 ├─ Filters:
 │  *   35. combined_speakers                   [Audio/Sink]
 │     110. output.combined_speakers_alsa_output [Stream/Output/Audio]
 └─ Streams:
       139. ShiftAtMidnight.exe
Video
 ├─ Sinks:
"""


class AudioParserTests(unittest.TestCase):
    def test_parse_status_outputs_only(self):
        entries = audio.parse_status(STATUS)
        self.assertEqual([e["id"] for e in entries], [54, 71, 35])
        self.assertEqual([e["name"] for e in entries],
                         ["GA106 High Definition Audio Controller Pro 9",
                          'MSI PRO MP251 (24.5" Monitor)', "combined_speakers"])
        self.assertTrue(entries[2]["from_filter"])
        self.assertTrue(entries[2]["is_default"])

    def test_parse_volume(self):
        self.assertEqual(audio.parse_volume("Volume: 0.45 [MUTED]"), (0.45, True))
        self.assertEqual(audio.parse_volume("Volume: 1.00"), (1.0, False))
        self.assertEqual(audio.parse_volume("Volume: 1.50"), (1.5, False))
        self.assertEqual(audio.parse_volume("Volume: 1.80"), (1.5, False))
        self.assertEqual(audio.parse_volume("bad output"), (None, False))

    def test_collect_outputs(self):
        calls = []

        def fake_run(args, timeout=6):
            calls.append(list(args))
            if args == ["status"]:
                return 0, STATUS, ""
            if args == ["inspect", "@DEFAULT_AUDIO_SINK@"]:
                return 0, "id 35, type PipeWire:Interface:Node\n", ""
            if args == ["get-volume", "54"]:
                return 0, "Volume: 0.80\n", ""
            if args == ["get-volume", "71"]:
                return 0, "Volume: 0.50 [MUTED]\n", ""
            if args == ["get-volume", "35"]:
                return 0, "Volume: 0.45 [MUTED]\n", ""
            if args == ["inspect", "35"]:
                return 0, '  * node.description = "All Speakers (Both Monitors)"\n', ""
            return 0, "", ""

        old_run = audio._run
        old_have = audio.have_wpctl
        audio._run = fake_run
        audio.have_wpctl = lambda: True
        try:
            state = audio.collect_outputs()
        finally:
            audio._run = old_run
            audio.have_wpctl = old_have
        self.assertTrue(state["ok"])
        outputs = state["outputs"]
        self.assertEqual([o["id"] for o in outputs], [35, 54, 71])
        combined = outputs[0]
        self.assertEqual(combined["name"], "All Speakers (Both Monitors)")
        self.assertTrue(combined["is_default"] and combined["muted"])
        self.assertEqual(combined["volume"], 0.45)
        self.assertEqual(outputs[2]["volume"], 0.5)
        self.assertTrue(outputs[2]["muted"])
        self.assertFalse(outputs[1]["is_default"])

    def test_missing_wpctl(self):
        old_have = audio.have_wpctl
        audio.have_wpctl = lambda: False
        try:
            state = audio.collect_outputs()
        finally:
            audio.have_wpctl = old_have
        self.assertFalse(state["ok"])
        self.assertIn("wpctl", state["error"])

    def test_action_commands(self):
        calls = []

        def fake_run(args, timeout=6):
            calls.append(list(args))
            return 0, "", ""

        old_run = audio._run
        audio._run = fake_run
        try:
            self.assertEqual(audio.set_volume(35, 1), (True, ""))
            self.assertEqual(audio.set_volume(35, -1), (True, ""))
            self.assertEqual(audio.set_mute(35, "toggle"), (True, ""))
            self.assertEqual(audio.set_default(35), (True, ""))
        finally:
            audio._run = old_run
        self.assertEqual(calls[0], ["set-volume", "-l", "1.5", "35", "5%+"])
        self.assertEqual(calls[1], ["set-volume", "-l", "1.5", "35", "5%-"])
        self.assertEqual(calls[2], ["set-mute", "35", "toggle"])
        self.assertEqual(calls[3], ["set-default", "35"])


if __name__ == "__main__":
    unittest.main()
