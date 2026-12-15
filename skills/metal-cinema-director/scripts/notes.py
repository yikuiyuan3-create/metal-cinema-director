"""Map version-bound notes to displayed frames and optional musical beats."""

import json
import math
import subprocess as sp
from fractions import Fraction

from inspect_clip import FORMATS, PROTOCOLS


def number(value):
    if type(value) not in (float, int) or abs(value) > 1e6 or not math.isfinite(value):
        raise ValueError("Expected a finite numeric time or tempo")
    return value


def prepare_notes(data, report):
    if not isinstance(data, dict) or data.get("sha256") != report["sha256"]:
        raise ValueError("Notes must match the movie SHA-256")
    notes = data.get("notes")
    if not isinstance(notes, list) or not 1 <= len(notes) <= 24:
        raise ValueError("Provide 1 to 24 review notes")
    video = report["video"]
    if video["off_grid_first_12"]:
        raise ValueError(
            "Review frames by time only on a verified constant-rate timeline"
        )
    rate = Fraction(video["fps"])
    width, height = video["size"]
    bpm = number(data["bpm"]) if "bpm" in data else None
    origin = number(data.get("beat_zero_s", 0))
    if bpm is not None and not 20 <= bpm <= 360:
        raise ValueError("BPM must be in the range 20 to 360")
    if "beat_zero_s" in data and (bpm is None or not 0 <= origin < video["duration_s"]):
        raise ValueError("Specify BPM and the time of a beat within the clip")
    result = []
    for i, item in enumerate(notes, 1):
        if not isinstance(item, dict):
            raise TypeError("Each note must be an object")
        at = number(item.get("time_s"))
        if not 0 <= at < video["duration_s"]:
            raise ValueError("Note outside the clip")
        frame = min(math.floor(Fraction(str(at)) * rate), video["frames"] - 1)
        box = item.get("box")
        if box is not None:
            if (
                not isinstance(box, list)
                or len(box) != 4
                or not all(type(v) is int for v in box)
            ):
                raise ValueError("Use four integer pixels for each box")
            x, y, w, h = box
            if min(x, y) < 0 or min(w, h) < 1 or x + w > width or y + h > height:
                raise ValueError("Review box outside the stored frame")
        text = item.get("text")
        layer = item.get("layer", "general")
        if not all(
            isinstance(s, str) and s.isprintable() and s.strip() and len(s) <= limit
            for s, limit in ((text, 300), (layer, 32))
        ):
            raise ValueError("Use short, single-line notes and layer names")
        entry = {
            "time_s": at,
            "frame": frame,
            "frame_s": round(float(frame / rate), 6),
            "layer": layer,
            "text": text,
            "box": box,
            "image": f"note-{i:02d}.png",
        }
        if bpm is not None:
            beat = round((at - origin) * bpm / 60)
            target = origin + beat * 60 / bpm
            entry.update(
                beat=beat,
                nearest_beat_s=round(target, 6),
                offset_ms=round((at - target) * 1000, 3),
            )
        result.append(entry)
    return result


def extract(movie, source, out, report):
    if not source.is_file() or source.stat().st_size > 65536:
        raise ValueError("Use a local review JSON up to 64 KiB")
    data = json.loads(source.read_text(encoding="utf-8"))
    notes = prepare_notes(data, report)
    for item in notes:
        filt = f"select=eq(n\\,{item['frame']})"
        if item["box"]:
            x, y, w, h = item["box"]
            filt += f",drawbox=x={x}:y={y}:w={w}:h={h}:color=0xff593e:t=3"
        target = out / item["image"]
        sp.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-xerror",
                *PROTOCOLS,
                *FORMATS,
                "-noautorotate",
                "-i",
                str(movie.resolve(strict=True)),
                "-map",
                "0:V:0",
                "-vf",
                filt,
                "-frames:v",
                "1",
                "-update",
                "1",
                "-n",
                str(target),
            ],
            check=True,
        )
        if not target.is_file():
            raise RuntimeError("Could not extract a review frame")
    return notes
