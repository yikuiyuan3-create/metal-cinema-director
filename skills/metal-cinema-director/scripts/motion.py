"""Measure repeated positions of a known, opaque high-contrast icon."""

import itertools
import math
import subprocess as sp
from fractions import Fraction
from pathlib import Path

import numpy as np
from inspect_clip import FORMATS, PROTOCOLS, digest
from PIL import Image, ImageDraw


def cursor_icon():
    navy = "#0e2039"
    cursor = Image.new("RGBA", (136, 154))
    dc = ImageDraw.Draw(cursor)
    dc.polygon(
        [(6, 6), (117, 90), (72, 92), (98, 131), (72, 146), (48, 103), (15, 137)],
        fill=navy,
        outline="white",
        width=7,
    )
    cursor = cursor.resize((40, 46), Image.Resampling.LANCZOS)
    return cursor


def sampler(icon):
    """Use opaque samples only. Do not resolve ambiguous candidates by guessing."""
    alpha = np.asarray(icon.getchannel("A"))
    yy, xx = np.nonzero(alpha > 248)
    if len(xx) < 32:
        raise ValueError("Icon needs 32 opaque pixels or more")
    luma = np.asarray(icon.convert("L"), dtype=np.int16)
    step = max(1, len(xx) // 192)
    yy, xx = yy[::step], xx[::step]
    ref = luma[yy, xx]
    if np.count_nonzero(ref < 90) < 3 or np.count_nonzero(ref > 170) < 3:
        raise ValueError("Use an icon with solid dark and light details")
    # Reject most candidates using dark anchor pixels, then compare the silhouette.
    dark = np.flatnonzero(ref < 90)
    anchors = dark[np.linspace(0, len(dark) - 1, 4, dtype=int)]

    def locate(frame):
        rows, cols = frame.shape[0] - icon.height + 1, frame.shape[1] - icon.width + 1
        mask = np.ones((rows, cols), dtype=bool)
        for a in anchors:
            patch = frame[yy[a] : yy[a] + rows, xx[a] : xx[a] + cols]
            mask &= np.abs(patch.astype(np.int16) - ref[a]) <= 60
        y, x = np.nonzero(mask)
        if not len(x) or len(x) > 20000:
            return None
        cost = np.abs(frame[y[:, None] + yy, x[:, None] + xx] - ref).mean(axis=1)
        best = int(cost.argmin())
        if cost[best] > 16 or np.count_nonzero(cost < cost[best] + 1.5) > 1:
            return None
        return int(x[best]), int(y[best])

    return locate


def measure(movie, video, track, roi, span):
    if track == "forma":
        icon = cursor_icon()
        roi = roi or [666, 222, 414, 366]
        span = span or [0.5, 1.5]
        fingerprint = "forma"
    else:
        path = Path(track)
        if not path.is_file() or not roi or not span:
            raise ValueError("A custom local PNG needs both --roi and --span")
        with Image.open(path, formats=["PNG"]) as src:
            if max(src.size) > 128:
                raise ValueError("Icon must fit in 128 by 128 pixels")
            icon = src.convert("RGBA")
        fingerprint = digest(path)
    x, y, w, h = roi
    width, height = video["size"]
    start, end = span
    if (
        min(x, y) < 0
        or x + w > width
        or y + h > height
        or w < icon.width
        or h < icon.height
    ):
        raise ValueError(
            "Tracking region must fit the stored frame and contain the icon"
        )
    if not 0 <= start < end <= video["duration_s"] or video["off_grid_first_12"]:
        raise ValueError("Choose an in-range span on a constant-rate clip")
    rate = Fraction(video["fps"])
    first, stop = (math.ceil(Fraction(str(s)) * rate) for s in (start, end))
    n = stop - first
    if n < 2 or n > 600 or w * h * n > 96_000_000:
        raise ValueError("Use 2 to 600 frames and at most 96 million cropped pixels")
    locate = sampler(icon)
    cmd = [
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
        f"trim=start_frame={first}:end_frame={stop},format=gray,crop={w}:{h}:{x}:{y}:exact=1",
        "-fps_mode",
        "passthrough",
        "-pix_fmt",
        "gray",
        "-f",
        "rawvideo",
        "pipe:1",
    ]
    raw = sp.check_output(cmd)
    if len(raw) != n * w * h:
        raise ValueError("Unexpected decoded sample count")
    positions = []
    for frame in np.frombuffer(raw, dtype=np.uint8).reshape(n, h, w):
        point = locate(frame)
        positions.append((x + point[0], y + point[1]) if point is not None else None)
    missing = positions.count(None)
    holds = []
    index = first
    for point, group in itertools.groupby(positions):
        length = sum(1 for _ in group)
        if length > 1 and point is not None:
            holds.append(
                {
                    "frame": index,
                    "length": length,
                    "seconds": round(float(index / rate), 6),
                }
            )
        index += length
    return {
        "status": "UNKNOWN" if missing else ("REVIEW" if holds else "PASS"),
        "template": fingerprint,
        "roi": list(roi),
        "span_s": list(span),
        "first_frame": first,
        "frames": n,
        "unmatched_frames": missing,
        "unique_positions": len(set(positions) - {None}),
        "holds": holds,
        "positions": positions,
    }
