"""Offline tests. The checks use tiny synthetic fixtures, never personal media."""

import json
import os
import subprocess as sp
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "skills" / "metal-cinema-director"
CLI = ROOT / "scripts" / "cinema.py"
sys.path.insert(0, str(CLI.parent))
import itertools

from score import MOTIONS, cues, position


class CameraTests(unittest.TestCase):
    def test_position_and_cues(self):
        for style in MOTIONS:
            path = [position(i / 2880, style) for i in range(2881)]
            self.assertAlmostEqual(path[0], 0)
            self.assertAlmostEqual(path[-1], 1)
            self.assertTrue(all(b > a for a, b in itertools.pairwise(path)))
            for j, cue in enumerate(cues(6, style)):
                self.assertLess(cue["rim_s"], cue["crossing_s"])
                self.assertAlmostEqual(
                    position(cue["crossing_s"] / 6, style),
                    (8.7 + 6.4 * j) / 24.5,
                    places=5,
                )


class LocalChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.folder = Path(cls.temp.name) / "自然 光"
        cls.folder.mkdir()
        for name, fps, kind, sound in [
            ("clip", 24, "testsrc2", True),
            ("fast", 48, "testsrc2", True),
            ("mute", 25, "testsrc2", False),
            ("black", 24, "color=c=black", True),
            ("still", 24, "color=c=blue", True),
        ]:
            sep = "=" if kind == "testsrc2" else ":"
            cmd = [
                "ffmpeg",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                f"{kind}{sep}s=320x180:r={fps}:d=1",
            ]
            if sound:
                cmd += ["-f", "lavfi", "-i", "sine=f=440:r=48000:d=1", "-c:a", "aac"]
            sp.run(
                cmd
                + [
                    "-c:v",
                    "libx264",
                    "-pix_fmt",
                    "yuv420p",
                    "-n",
                    str(cls.folder / (name + ".mp4")),
                ],
                check=True,
            )

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def invoke(self, *args, code):
        out = self.folder / self._testMethodName
        p = sp.run(
            [sys.executable, str(CLI), *args, "--out", str(out)],
            cwd=self.folder,
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(p.returncode, code, p.stdout + p.stderr)
        if code != 2:
            report = json.loads((out / "report.json").read_text())
            self.assertEqual(
                report["status"], {0: "PASS", 1: "FAIL", 3: "REVIEW"}[code]
            )
            self.assertTrue((out / "review.png").read_bytes().startswith(b"\x89PNG"))
            self.assertEqual(len(report["sha256"]), 64)
            return report

    def test_cfr24(self):
        a = self.invoke("check", "clip.mp4", "--seconds", "1", "--fps", "24", code=0)
        self.assertEqual(a["video"]["frames"], 24)
        self.assertIsNotNone(a["audio"]["true_peak_dbtp"])

    def test_cfr48(self):
        self.assertEqual(self.invoke("check", "fast.mp4", code=0)["video"]["fps"], "48")

    def test_wrong_rate(self):
        a = self.invoke("check", "fast.mp4", "--fps", "24", code=1)
        self.assertTrue(a["video"]["off_grid_first_12"])

    def test_bad_size_duration(self):
        a = self.invoke("check", "clip.mp4", "--size", "4k", "--seconds", "3", code=1)
        self.assertGreaterEqual(len(a["errors"]), 2)

    def test_audio_required(self):
        self.invoke("check", "mute.mp4", code=1)

    def test_audio_optional(self):
        self.invoke("check", "mute.mp4", "--allow-silent", "--fps", "25", code=0)

    def test_no_audio(self):
        self.invoke("check", "mute.mp4", "--no-audio", code=0)

    def test_unexpected_audio(self):
        self.invoke("check", "clip.mp4", "--no-audio", code=1)

    def test_black(self):
        a = self.invoke("check", "black.mp4", code=3)
        self.assertIn("black_start", {event["event"] for event in a["events"]})

    def test_still(self):
        a = self.invoke("check", "still.mp4", code=3)
        self.assertIn("freeze_start", {event["event"] for event in a["events"]})

    def test_corrupt(self):
        (self.folder / "broken.mp4").write_bytes(b"broken")
        self.invoke("check", "broken.mp4", code=2)

    def test_no_overwrite(self):
        target = self.folder / self._testMethodName
        target.mkdir()
        (target / "report.json").write_text("keep me")
        self.invoke("check", "clip.mp4", code=2)
        self.assertEqual((target / "report.json").read_text(), "keep me")

    def test_excess_duration(self):
        self.invoke("render", "--seconds", "61", code=2)
        self.assertFalse((self.folder / self._testMethodName).exists())

    @unittest.skipUnless(os.getenv("TEST_METAL") == "1", "requires macOS with Metal")
    def test_render(self):
        a = self.invoke(
            "render",
            "--seconds",
            "2",
            "--fps",
            "30",
            "--look",
            "ember",
            "--motion",
            "settle",
            code=0,
        )
        self.assertEqual(a["video"]["frames"], 60)
        self.assertEqual(len(a["render"]["cues"]), 3)
        self.assertEqual(a["audio"]["channels"], 2)


if __name__ == "__main__":
    unittest.main()
