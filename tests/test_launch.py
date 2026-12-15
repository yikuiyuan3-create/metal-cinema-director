"""Offline tests of layered production, cadence and revision notes."""

import importlib.util
import json
import os
import subprocess as sp
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = (
    Path(__file__).resolve().parents[1] / "skills" / "metal-cinema-director" / "scripts"
)
CLI = SCRIPTS / "cinema.py"
sys.path.insert(0, str(SCRIPTS))
from inspect_clip import digest
from notes import prepare_notes
from plates import NAMES, reuse_plates

HAS_LIBS = all(importlib.util.find_spec(name) for name in ("numpy", "PIL"))


class MovieTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def invoke(self, name, *args, expect=(0,)):
        out = self.root / name
        result = sp.run(
            [sys.executable, str(CLI), *args, "--out", str(out)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertIn(result.returncode, expect, result.stdout + result.stderr)
        self.assertNotIn("PRIVATE_REVIEW_TEXT", result.stdout + result.stderr)
        if result.returncode == 2:
            self.assertFalse((out / "report.json").exists())
            return None
        return json.loads((out / "report.json").read_text(encoding="utf-8"))


class ReviewTests(MovieTests):
    def test_note_on_fractional_clip_and_hash(self):
        clip = self.root / "source.mp4"
        sp.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "testsrc2=s=320x180:r=60:d=1.5",
                "-c:v",
                "libx264",
                str(clip),
            ],
            check=True,
        )
        notes = self.root / "notes.json"
        data = {
            "sha256": digest(clip),
            "bpm": 120,
            "beat_zero_s": 0.2,
            "notes": [
                {"time_s": 0.75, "text": "PRIVATE_REVIEW_TEXT", "box": [4, 8, 64, 40]}
            ],
        }
        notes.write_text(json.dumps(data))
        args = [
            "check",
            str(clip),
            "--no-audio",
            "--seconds",
            "1.5",
            "--notes",
            str(notes),
        ]
        report = self.invoke("notes", *args)
        note = report["notes"][0]
        self.assertEqual(note["frame"], 45)
        self.assertEqual(note["offset_ms"], 50)
        self.assertTrue((self.root / "notes" / note["image"]).is_file())
        data["sha256"] = "0" * 64
        notes.write_text(json.dumps(data))
        self.invoke("mismatch", *args, expect=(2,))
        self.assertFalse((self.root / "mismatch" / note["image"]).exists())

    def test_invalid_notes(self):
        report = {
            "sha256": "abc",
            "video": {
                "size": [320, 180],
                "duration_s": 1.5,
                "fps": "60",
                "frames": 90,
                "off_grid_first_12": [],
            },
        }
        for update in [
            {"box": [290, 0, 31, 1]},
            {"time_s": 1.5},
            {"time_s": float("nan")},
            {"text": "\n"},
            {"time_s": False},
            {"box": [0, 0, 2, "3"]},
        ]:
            with self.subTest(update=update), self.assertRaises(ValueError):
                prepare_notes(
                    {
                        "sha256": "abc",
                        "notes": [{"time_s": 1, "text": "check", **update}],
                    },
                    report,
                )

    def test_invalid_options(self):
        self.invoke("blades", "launch", "--blades", "65", expect=(2,))
        self.invoke("bad", "check", "clip.mp4", "--span", "0", "1", expect=(2,))

    def test_manifest_selective_reuse(self):
        source = self.root / "source"
        old = source / "plates"
        old.mkdir(parents=True)
        cache = self.root / "new"
        cache.mkdir()
        signature = {"blades": 52, "scene_sha256": "demo"}
        for name in NAMES:
            (old / name).write_text(name)
        hashes = {name: digest(old / name) for name in NAMES}
        (source / "plates.json").write_text(
            json.dumps({"signature": signature, "sha256": hashes})
        )
        (old / NAMES[3]).write_text("broken")
        (old / NAMES[4]).unlink()
        self.assertEqual(reuse_plates(source, cache, signature), 118)
        self.assertFalse((cache / NAMES[3]).exists())
        self.assertFalse((cache / NAMES[4]).exists())
        (cache / NAMES[1]).write_text("edit")
        self.assertEqual(digest(old / NAMES[1]), hashes[NAMES[1]])
        with self.assertRaises(ValueError):
            reuse_plates(source, cache, {**signature, "blades": 36})
        with self.assertRaises(ValueError):
            reuse_plates(source, cache, {**signature, "scene_sha256": "different"})


@unittest.skipUnless(HAS_LIBS, "optional Pillow and NumPy")
class CadenceTests(MovieTests):
    def fixture(self, updates, hidden=False):
        from motion import cursor_icon
        from PIL import Image, ImageDraw

        cursor = cursor_icon()
        icon = self.root / "cursor.png"
        cursor.save(icon)
        clip = self.root / "test.mp4"
        # A moving stripe makes each full frame different, even during cursor holds.
        cmd = [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            "320x180",
            "-r",
            "60",
            "-i",
            "pipe:0",
            "-c:v",
            "libx264",
            "-crf",
            "14",
            "-pix_fmt",
            "yuv420p",
            str(clip),
        ]
        with sp.Popen(cmd, stdin=sp.PIPE) as p:
            for i in range(60):
                frame = Image.new("RGB", (320, 180), "#e9f1ff")
                ImageDraw.Draw(frame).rectangle((i * 4, 12, i * 4 + 24, 46), "#3465de")
                x = 16 + int((i * updates // 60) * 220 / updates)
                if not hidden or i != 13:
                    frame.paste(cursor, (x, 70), cursor)
                p.stdin.write(frame.tobytes())
        self.assertEqual(p.returncode, 0)
        return [
            "check",
            str(clip),
            "--fps",
            "60",
            "--no-audio",
            "--track",
            str(icon),
            "--span",
            "0",
            "1",
            "--roi",
            "0",
            "52",
            "300",
            "100",
        ]

    def test_24_updates_in_60_fps(self):
        report = self.invoke("slow", *self.fixture(24), expect=(3,))
        self.assertEqual(report["video"]["frames"], 60)
        self.assertEqual(report["video"]["max_drift_ms"], 0)
        self.assertFalse(report["events"])
        self.assertEqual(report["motion"]["unique_positions"], 24)
        self.assertEqual([h["length"] for h in report["motion"]["holds"]], [3, 2] * 12)

    def test_native_60(self):
        motion = self.invoke("smooth", *self.fixture(60))["motion"]
        self.assertEqual(motion["unique_positions"], 60)
        self.assertEqual(motion["status"], "PASS")
        self.assertEqual(motion["holds"], [])

    def test_occlusion_unknown(self):
        motion = self.invoke("hidden", *self.fixture(60, True), expect=(3,))["motion"]
        self.assertEqual(motion["status"], "UNKNOWN")
        self.assertIsNone(motion["positions"][13])

    def test_out_of_bounds(self):
        args = self.fixture(60)
        args[-1] = "200"
        self.invoke("bounds", *args, expect=(2,))

    def test_ambiguous_icon(self):
        import numpy as np
        from motion import cursor_icon, sampler
        from PIL import Image

        icon = cursor_icon()
        frame = Image.new("RGB", (160, 100), "#e9f1ff")
        for x in (10, 90):
            frame.paste(icon, (x, 4), icon)
        self.assertIsNone(sampler(icon)(np.asarray(frame.convert("L"))))

    @unittest.skipUnless(
        os.getenv("TEST_LAUNCH") == "1", "requires Blender with Metal and macOS fonts"
    )
    def test_full_launch_and_revision(self):
        a = self.invoke("v1", "launch", expect=(0, 3))
        self.assertEqual(a["video"]["frames"], 450)
        self.assertEqual(a["video"]["size"], [1280, 720])
        self.assertEqual(a["audio"]["channels"], 2)
        self.assertEqual(a["render"]["plates_rendered"], 120)
        self.assertEqual(a["motion"]["unique_positions"], 60)
        first = self.root / "v1"
        b = self.invoke(
            "v2", "launch", "--reuse", str(first), "--title", "蓝色螺旋", expect=(0, 3)
        )
        self.assertEqual(b["render"]["plates_reused"], 120)
        self.assertEqual(b["render"]["plates_rendered"], 0)
        self.assertNotEqual(b["sha256"], a["sha256"])
        self.assertEqual(digest(first / "movie.mp4"), a["sha256"])
        (first / "plates" / "083.png").write_bytes(b"bad")
        c = self.invoke("v3", "launch", "--reuse", str(first), expect=(0, 3))
        self.assertEqual(c["render"]["plates_reused"], 119)
        self.assertEqual(c["render"]["plates_rendered"], 1)
        self.assertEqual(c["motion"]["status"], "PASS")
