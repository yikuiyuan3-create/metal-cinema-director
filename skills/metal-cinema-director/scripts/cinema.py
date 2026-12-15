#!/usr/bin/env python3
"""Render Tide Gates or a layered Forma launch concept, or check a local clip."""

import argparse
import importlib.util
import json
import os
import platform
import shutil
import subprocess as sp
import sys
import tempfile
import time
from pathlib import Path

sys.dont_write_bytecode = True
from inspect_clip import RATES, SIZES, inspect
from plates import blender_path
from score import MOTIONS, cues, position, write_score

ASSETS = Path(__file__).resolve().parents[1] / "assets"
LOOKS = ("dawn", "ice", "ember")


def options():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    sub.add_parser("doctor", help="inspect tools without starting a render")
    launch = sub.add_parser(
        "launch", help="render the 7.5 second Forma UI + Blender concept"
    )
    launch.add_argument("--out", type=Path, required=True, help="new output directory")
    launch.add_argument("--title", default="从一片到一环", help="single-line end title")
    launch.add_argument("--blades", type=int, default=52, metavar="24..64")
    launch.add_argument("--reuse", type=Path, help="previous launch output directory")
    launch.set_defaults(
        size="720p", fps=60, seconds=7.5, track="forma", roi=None, span=None
    )
    for name in ("render", "check"):
        q = sub.add_parser(name)
        q.add_argument("--out", required=True, type=Path, help="new output directory")
        q.add_argument("--size", choices=SIZES)
        q.add_argument("--fps", type=int, choices=RATES)
        q.add_argument(
            "--seconds", type=int if name == "render" else float, metavar="N"
        )
        if name == "render":
            q.set_defaults(size="720p", fps=24, seconds=6)
            q.add_argument("--look", choices=LOOKS, default=LOOKS[0])
            q.add_argument("--motion", choices=MOTIONS, default=MOTIONS[0])
        else:
            q.add_argument("movie", type=Path)
            q.add_argument(
                "--track", help="forma, or a local high-contrast PNG template"
            )
            q.add_argument("--roi", nargs=4, type=int, metavar=("X", "Y", "W", "H"))
            q.add_argument("--span", nargs=2, type=float, metavar=("START", "END"))
            q.add_argument(
                "--notes", type=Path, help="local SHA-bound, time-coded review JSON"
            )
            opt = q.add_mutually_exclusive_group()
            opt.add_argument(
                "--allow-silent", action="store_true", help="audio optional"
            )
            opt.add_argument(
                "--no-audio", action="store_true", help="require no audio stream"
            )
    args = p.parse_args()
    if args.action == "launch" and not 24 <= args.blades <= 64:
        p.error("--blades must be in the range 24 to 64")
    if args.action == "check" and (args.roi or args.span) and not args.track:
        p.error("--roi and --span require --track")
    if args.action in ("render", "check") and args.seconds is not None:
        limit = 60 if args.action == "render" else 600
        if not 0 < args.seconds <= limit:
            p.error(f"--seconds must be positive and at most {limit}")
    return args


def capabilities():
    av = all(shutil.which(name) for name in ("ffmpeg", "ffprobe"))
    if av:
        filters = sp.check_output(["ffmpeg", "-hide_banner", "-filters"], text=True)
        av = all(
            name in filters
            for name in (
                "blackdetect",
                "freezedetect",
                "ebur128",
                "silencedetect",
                "tile",
                "select",
            )
        )
    mac = platform.system() == "Darwin"
    compiler = bool(
        mac
        and shutil.which("xcrun")
        and sp.run(
            ["xcrun", "--find", "clang++"], check=False, capture_output=True
        ).returncode
        == 0
    )
    video = False
    if av:
        enc = sp.check_output(["ffmpeg", "-hide_banner", "-encoders"], text=True)
        video = "libx264 " in enc and " aac " in enc
    libs = all(importlib.util.find_spec(name) is not None for name in ("numpy", "PIL"))
    fonts = all(
        (Path("/System/Library/Fonts") / name).is_file()
        for name in (
            "Hiragino Sans GB.ttc",
            "Supplemental/Arial.ttf",
            "Supplemental/Arial Bold.ttf",
        )
    )
    blender = bool(blender_path())
    return {
        "check_tools": av,
        "macOS": mac,
        "compiler": compiler,
        "h264_aac_encoders": video,
        "render_tools": compiler and video and av,
        "metal_runtime": "tested at render time",
        "blender_optional": blender,
        "pillow_numpy": libs,
        "launch_fonts": fonts,
        "launch_tools": av and video and mac and blender and libs and fonts,
        "tracking_tools": av and libs,
    }


def render(args, out):
    w, h = SIZES[args.size]
    frames = args.fps * args.seconds
    with tempfile.TemporaryDirectory(dir=out) as folder:
        tmp = Path(folder)
        host, wav = tmp / "render", tmp / "audio.wav"
        sp.run(
            [
                "xcrun",
                "clang++",
                "-O2",
                "-std=c++17",
                "-fobjc-arc",
                "-framework",
                "Foundation",
                "-framework",
                "Metal",
                str(ASSETS / "renderer.mm"),
                "-o",
                str(host),
            ],
            check=True,
        )
        write_score(wav, args.seconds, args.motion)
        timeline = tmp / "positions.txt"
        timeline.write_text(
            "".join(
                f"{position(i / frames, args.motion):.10f}\n" for i in range(frames)
            ),
            encoding="ascii",
        )
        target = tmp / "movie.mp4"
        cmd = [
            str(host),
            str(ASSETS / "tide.metal"),
            str(w),
            str(h),
            str(frames),
            str(LOOKS.index(args.look)),
        ]
        encode = [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgba",
            "-s",
            f"{w}x{h}",
            "-r",
            str(args.fps),
            "-i",
            "pipe:0",
            "-i",
            str(wav),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-vf",
            "scale=out_color_matrix=bt709,format=yuv420p",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-colorspace",
            "bt709",
            "-c:v",
            "libx264",
            "-threads",
            "8",
            "-preset",
            "veryfast",
            "-crf",
            "16",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            "-movflags",
            "+faststart",
            "-n",
            str(target),
        ]
        start = time.monotonic()
        with (
            timeline.open("rb") as data,
            sp.Popen(cmd, stdin=data, stdout=sp.PIPE) as process,
        ):
            try:
                result = sp.run(encode, check=False, stdin=process.stdout)
            finally:
                process.stdout.close()
            if process.wait() or result.returncode:
                raise RuntimeError(
                    "Metal render or FFmpeg encode failed. See diagnostics above."
                )
        elapsed = round(time.monotonic() - start, 3)
        final = out / "movie.mp4"
        # Publish only complete encodes, without replacing an existing file.
        os.link(target, final)
    return final, {
        "look": args.look,
        "motion": args.motion,
        "render_encode_s": elapsed,
        "cues": cues(args.seconds, args.motion),
    }


def main():
    args = options()
    start = time.monotonic()
    tools = capabilities()
    if args.action == "doctor":
        print(json.dumps(tools, indent=2))
        return 0 if tools["check_tools"] else 2
    if not tools[args.action + "_tools"]:
        required = {
            "check": "FFmpeg and ffprobe",
            "render": "FFmpeg, macOS, Metal and developer tools",
            "launch": "FFmpeg, macOS fonts, NumPy, Pillow and Blender with Cycles Metal",
        }
        raise RuntimeError(
            f"Missing tools. Run doctor. {args.action} needs {required[args.action]}."
        )
    if getattr(args, "track", None) and not tools["tracking_tools"]:
        raise RuntimeError(
            "Tracking needs Pillow and NumPy in this Python environment."
        )
    out = args.out.absolute()
    if out.exists() or out.is_symlink():
        raise ValueError("Output path already exists. Choose a new directory.")
    if args.action == "check" and not args.movie.is_file():
        raise ValueError("Input must be a local video file.")
    out.mkdir(parents=True, exist_ok=False)
    audio = "required"
    if args.action == "render":
        movie, details = render(args, out)
    elif args.action == "launch":
        from launch import CUES, launch

        movie, details = launch(args, out)
    else:
        movie, details = args.movie, None
        if args.allow_silent:
            audio = "optional"
        elif args.no_audio:
            audio = "none"
    report = inspect(
        movie, out, size=args.size, fps=args.fps, seconds=args.seconds, audio=audio
    )
    if details:
        report["render"] = details
    if args.action == "launch":
        with (out / "cues.json").open("x", encoding="utf-8") as file:
            json.dump(
                {"sha256": report["sha256"], "notes": CUES},
                file,
                ensure_ascii=False,
                indent=2,
            )
    if getattr(args, "track", None):
        from motion import measure

        if report["video"]["off_grid_first_12"]:
            report["motion"] = {"status": "UNKNOWN", "reason": "unexpected timeline"}
        else:
            report["motion"] = measure(
                movie, report["video"], args.track, args.roi, args.span
            )
        if report["motion"]["status"] != "PASS":
            report["review"].append("local motion has holds or unmatched frames")
            if report["status"] == "PASS":
                report["status"] = "REVIEW"
    if args.action == "check" and args.notes:
        from notes import extract

        report["notes"] = extract(movie, args.notes, out, report)
    report["job_seconds"] = round(time.monotonic() - start, 3)
    text = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    with (out / "report.json").open("x", encoding="utf-8") as dst:
        dst.write(text + "\n")
    if "notes" in report:
        # Keep free-text feedback out of shell output.
        report["notes"] = len(report["notes"])
    if "motion" in report:
        report["motion"].pop("positions", None)
    print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
    return {"PASS": 0, "REVIEW": 3, "FAIL": 1}[report["status"]]


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (
        OSError,
        ImportError,
        TypeError,
        ValueError,
        KeyError,
        RuntimeError,
        sp.SubprocessError,
        ZeroDivisionError,
    ) as exc:
        if isinstance(exc, sp.CalledProcessError):
            print(
                f"Tool failed: {Path(exc.cmd[0]).name}, exit {exc.returncode}",
                file=sys.stderr,
            )
            if exc.stderr:
                print(str(exc.stderr)[-800:], file=sys.stderr)
        else:
            print(f"Cannot complete: {exc}", file=sys.stderr)
        sys.exit(2)
