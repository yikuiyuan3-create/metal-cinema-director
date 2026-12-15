"""Build a layered, local 720p60 product concept in a new job directory."""

import os
import subprocess as sp
import tempfile
import time
from pathlib import Path

from forma import F, H, N, W, compositor
from launch_audio import write_music
from plates import prepare

# An editable shot list. Time zero is the first displayed frame.
CUES = [
    {
        "time_s": 1.0,
        "layer": "ui",
        "text": "核对叶片数量和光标运动",
        "box": [655, 225, 532, 357],
    },
    {
        "time_s": 1.95,
        "layer": "sound",
        "text": "核对按钮与点击声",
        "box": [877, 498, 306, 78],
    },
    {
        "time_s": 2.3,
        "layer": "composite",
        "text": "核对线框与实体轮廓",
        "box": [189, 110, 534, 534],
    },
    {"time_s": 3.8, "layer": "3d", "text": "查看旋转中的叶片边缘和高光"},
    {
        "time_s": 6.5,
        "layer": "title",
        "text": "核对落版和字形",
        "box": [84, 258, 512, 221],
    },
]


def launch(args, out):
    sample = compositor(out / "plates", args.blades, args.title)
    details = prepare(out, args.blades, args.reuse)
    start = time.monotonic()
    final = out / "movie.mp4"
    with tempfile.TemporaryDirectory(dir=out) as folder:
        temp = Path(folder)
        wav, mp4 = temp / "audio.wav", temp / "movie.mp4"
        write_music(str(wav))
        cmd = [
            "ffmpeg",
            "-nostdin",
            "-loglevel",
            "error",
            "-xerror",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{W}x{H}",
            "-r",
            str(F),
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
            "-colorspace",
            "bt709",
            "-color_trc",
            "bt709",
            "-color_primaries",
            "bt709",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "15",
            "-c:a",
            "aac",
            "-b:a",
            "224k",
            "-movflags",
            "+faststart",
            "-n",
            str(mp4),
        ]
        with sp.Popen(cmd, stdin=sp.PIPE) as proc:
            for frame in range(N):
                proc.stdin.write(sample(frame).tobytes())
        if proc.returncode:
            raise RuntimeError("Failed to encode the product concept")
        os.link(mp4, final)
    details["composite_audio_encode_s"] = round(time.monotonic() - start, 3)
    details["scene"] = "Forma"
    return final, details
