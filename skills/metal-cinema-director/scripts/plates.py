"""Build or selectively reuse the transparent, independent Blender layer."""

import json
import shutil
import subprocess as sp
import time
from pathlib import Path

from inspect_clip import digest

SCENE = Path(__file__).with_name("ring_scene.py")
NAMES = tuple(f"{i:03d}.png" for i in range(120))


def blender_path():
    default = Path("/Applications/Blender.app/Contents/MacOS/Blender")
    return shutil.which("blender") or (str(default) if default.is_file() else None)


def validate_png(path):
    from PIL import Image

    with Image.open(path, formats=["PNG"]) as image:
        if image.size != (840, 840) or image.mode != "RGBA":
            raise ValueError(f"Unexpected plate dimensions or channels in {path.name}")
        image.load()


def reuse_plates(source, target, signature):
    """Never change the source. Copy only frames that match its manifest."""
    manifest = source / "plates.json"
    if not manifest.is_file() or manifest.stat().st_size > 65536:
        raise ValueError("--reuse expects a previous launch directory with plates.json")
    data = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("signature") != signature:
        raise ValueError(
            "Scene, blade count or Blender build changed. Omit --reuse for a fresh render."
        )
    hashes = data.get("sha256")
    if not isinstance(hashes, dict) or (source / "plates").is_symlink():
        raise ValueError("Invalid plate cache")
    reused = 0
    for name in NAMES:
        old, new = source / "plates" / name, target / name
        if old.is_symlink() or not old.is_file() or old.stat().st_size > 8_000_000:
            continue
        if digest(old) != hashes.get(name):
            continue
        shutil.copyfile(old, new)
        if digest(new) != hashes[name]:
            raise ValueError(f"Source changed during copy of {name}")
        reused += 1
    return reused


def prepare(out, count, source):
    start = time.monotonic()
    engine = blender_path()
    if not engine:
        raise RuntimeError("Install Blender with Cycles Metal support to use launch.")
    version = sp.check_output([engine, "--version"], text=True)
    signature = {
        "scene_sha256": digest(SCENE),
        "blades": count,
        "blender": version.splitlines()[0],
        "build": next(
            (line.strip() for line in version.splitlines() if "build hash:" in line), ""
        ),
    }
    folder = out / "plates"
    folder.mkdir()
    reused = reuse_plates(source, folder, signature) if source else 0
    if reused < len(NAMES):
        with (out / "blender.log").open("xb") as log:
            result = sp.run(
                [
                    engine,
                    "-b",
                    "--factory-startup",
                    "--disable-autoexec",
                    "--python-exit-code",
                    "1",
                    "--python",
                    str(SCENE),
                    "--",
                    "--out",
                    str(folder),
                    "--blades",
                    str(count),
                ],
                check=False,
                stdout=log,
                stderr=sp.STDOUT,
            )
        if result.returncode:
            raise RuntimeError(
                "Blender could not render the plates. See blender.log in the new output."
            )
    checksums = {}
    for name in NAMES:
        validate_png(folder / name)
        checksums[name] = digest(folder / name)
    with (out / "plates.json").open("x", encoding="utf-8") as file:
        json.dump({"signature": signature, "sha256": checksums}, file, indent=2)
    return {
        "plates_reused": reused,
        "plates_rendered": len(NAMES) - reused,
        "plates_seconds": round(time.monotonic() - start, 3),
        "signature": signature,
    }
