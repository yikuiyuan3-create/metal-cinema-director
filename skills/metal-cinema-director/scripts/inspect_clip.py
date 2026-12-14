"""Local CFR delivery checks for short movies. No third-party Python modules."""

import hashlib
import itertools
import json
import math
import re
import subprocess
from fractions import Fraction
from pathlib import Path

SIZES = {"720p": (1280, 720), "1080p": (1920, 1080), "4k": (3840, 2160)}
RATES = (24, 25, 30, 48, 50, 60)
PROTOCOLS = ["-protocol_whitelist", "file,pipe"]
# Local, self-contained media containers only. Do not open playlist inputs.
FORMATS = ["-format_whitelist", "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,avi,flv,mpegts"]


def run(cmd):
    return subprocess.run(
        cmd, check=True, capture_output=True, text=True, errors="replace"
    )


def probe(movie, *opts):
    args = [
        "ffprobe",
        "-v",
        "error",
        *PROTOCOLS,
        *FORMATS,
        *opts,
        "-of",
        "json",
        str(movie),
    ]
    return json.loads(run(args).stdout)


def digest(path):
    sha = hashlib.sha256()
    with path.open("rb") as src:
        for chunk in iter(lambda: src.read(2**20), b""):
            sha.update(chunk)
    return sha.hexdigest()


def get_number(info, key):
    try:
        x = float(info.get(key))
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def inspect(movie, out, *, size=None, fps=None, seconds=None, audio="required"):
    movie = Path(movie).resolve(strict=True)
    if not movie.is_file():
        raise ValueError("Choose a local movie file.")
    meta = probe(movie, "-show_streams", "-show_format")
    streams = meta["streams"]
    video = next(
        (
            s
            for s in streams
            if s["codec_type"] == "video"
            and not s.get("disposition", {}).get("attached_pic")
        ),
        None,
    )
    tracks = [s for s in streams if s["codec_type"] == "audio"]
    if not video:
        raise ValueError("No video stream.")
    width, height = video["width"], video["height"]
    duration = get_number(video, "duration") or get_number(meta["format"], "duration")
    if not duration or not 0 < duration <= 600 or width * height > 4096 * 2304:
        raise ValueError(
            "Check expects a short clip up to 600 s and 4096 × 2304 pixels."
        )
    try:
        rate = Fraction(video["avg_frame_rate"])
    except (ValueError, ZeroDivisionError):
        rate = Fraction(video["r_frame_rate"])
    if not 0 < rate <= 240:
        raise ValueError("Unsupported or missing frame rate.")
    tb = Fraction(video["time_base"])
    if tb <= 0:
        raise ValueError("Invalid video time base.")
    selected = str(video["index"])
    decoded = probe(movie, "-select_streams", selected, "-show_entries", "frame=pts")[
        "frames"
    ]
    if not decoded or any("pts" not in f for f in decoded):
        raise ValueError("No frames or missing presentation timestamps.")
    pts = [int(f["pts"]) for f in decoded]
    n = len(pts)
    required_rate = Fraction(fps) if fps else rate
    interval = 1 / required_rate
    tolerance = float(tb) + 1e-8
    errors, review = [], []
    if size and (width, height) != SIZES[size]:
        errors.append("stored resolution differs from delivery target")
    if fps and abs(float(rate - fps)) > 0.001:
        errors.append("frame rate differs from delivery target")
    if seconds is not None and (
        abs(duration - seconds) > tolerance or n != round(seconds * required_rate)
    ):
        errors.append("duration or frame count differs from target")
    if abs(n / float(required_rate) - duration) > max(tolerance, float(interval)):
        errors.append("duration does not agree with decoded frame count")
    if not tracks and audio == "required":
        errors.append("missing required audio")
    if tracks and audio == "none":
        errors.append("expected a video with no audio stream")
    if len(tracks) > 1:
        review.append("multiple audio streams; signal analysis covers only the first")
    if any(b <= a for a, b in itertools.pairwise(pts)):
        errors.append("non-increasing presentation timestamps")
    drift = [abs(float((p - pts[0]) * tb - i * interval)) for i, p in enumerate(pts)]
    off = [i for i, delta in enumerate(drift) if delta > tolerance]
    if off:
        errors.append("irregular or unexpected constant-rate timeline")
    base = [
        "ffmpeg",
        "-nostdin",
        "-hide_banner",
        "-nostats",
        "-xerror",
        *PROTOCOLS,
        *FORMATS,
        "-i",
        str(movie),
    ]
    cmd = base + [
        "-map",
        "0:" + selected,
        "-vf",
        "blackdetect=d=0.10:pic_th=0.99:pix_th=0.04,freezedetect=n=-55dB:d=0.30",
    ]
    audio_info = None
    if tracks:
        cmd += [
            "-map",
            "0:a:0",
            "-af",
            "silencedetect=n=-55dB:d=0.40,ebur128=peak=true:framelog=verbose",
        ]
        a = tracks[0]
        audio_info = {
            "codec": a.get("codec_name"),
            "channels": a.get("channels"),
            "sample_rate": a.get("sample_rate"),
            "duration_s": get_number(a, "duration"),
        }
        vs, aus = get_number(video, "start_time"), get_number(a, "start_time")
        if vs is not None and aus is not None:
            audio_info["start_delta_s"] = round(aus - vs, 6)
            if abs(aus - vs) > max(0.025, float(interval)):
                review.append("audio and video start times differ")
        if audio_info["duration_s"] is None or vs is None or aus is None:
            review.append("stream timestamps incomplete; check audio sync manually")
        elif abs(aus + audio_info["duration_s"] - vs - duration) > max(
            0.025, float(interval)
        ):
            review.append("audio and video end times differ")
    log = run(cmd + ["-f", "null", "-"]).stderr
    markers = [
        {"event": k, "seconds": float(v)}
        for k, v in re.findall(
            r"(black_start|black_end|freeze_start|freeze_end|silence_start|silence_end):\s*(-?[0-9.]+)",
            log,
        )
    ]
    if markers:
        review.append("inspect detected dark, static or quiet intervals")
    if tracks:
        for key, pat in (
            ("lufs", r"\bI:\s*(-?[\d.]+|-inf) LUFS"),
            ("true_peak_dbtp", r"Peak:\s*(-?[\d.]+|-inf) dBFS"),
        ):
            matches = re.findall(pat, log)
            value = matches[-1] if matches else None
            audio_info[key] = float(value) if value and value != "-inf" else None
        peak = audio_info["true_peak_dbtp"]
        if peak is None or audio_info["lufs"] is None:
            review.append("check for silence or unavailable loudness data")
        elif peak > -1:
            review.append("true peak above -1 dBTP; check delivery headroom")
    indexes = sorted({round(i * (n - 1) / 11) for i in range(12)})
    filt = "select='" + "+".join(f"eq(n\\,{i})" for i in indexes) + "'"
    filt += ",scale=480:270:force_original_aspect_ratio=decrease,pad=480:270:(ow-iw)/2:(oh-ih)/2,setsar=1"
    filt += ",tile=3x4:nb_frames=" + str(len(indexes)) + ":padding=4:color=0x11151b"
    run(
        base
        + [
            "-v",
            "error",
            "-map",
            "0:" + selected,
            "-vf",
            filt,
            "-frames:v",
            "1",
            "-update",
            "1",
            "-n",
            str(out / "review.png"),
        ]
    )
    if not (out / "review.png").is_file():
        raise ValueError("Missing review sheet.")
    return {
        "status": "FAIL" if errors else ("REVIEW" if review else "PASS"),
        "errors": errors,
        "review": review,
        "events": markers,
        "video": {
            "size": [width, height],
            "codec": video.get("codec_name"),
            "fps": str(rate),
            "duration_s": duration,
            "frames": n,
            "time_base": str(tb),
            "max_drift_ms": round(max(drift) * 1000, 6),
            "off_grid_first_12": off[:12],
        },
        "audio": audio_info,
        "audio_tracks": len(tracks),
        "review_seconds": [round(float((pts[i] - pts[0]) * tb), 5) for i in indexes],
        "expected": {"size": size, "fps": fps, "seconds": seconds, "audio": audio},
        "sha256": digest(movie),
        "bytes": movie.stat().st_size,
    }
