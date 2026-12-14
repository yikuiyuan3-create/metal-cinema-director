"""Blender-only Metal benchmark. Start a fresh factory session, never edit a user file."""

import argparse
import json
import sys
import time
from pathlib import Path

import bpy


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--size", choices=["720p", "1080p", "4k"], default="720p")
    parser.add_argument("--samples", type=int, choices=[8, 16, 32, 64], default=16)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    if (
        not bpy.app.background
        or bpy.data.filepath
        or "--factory-startup" not in sys.argv
    ):
        raise RuntimeError("Run headless with --factory-startup and no input file.")
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"
    prefs.refresh_devices()
    for dev in prefs.devices:
        dev.use = dev.type == "METAL"
    if not any(dev.use for dev in prefs.devices):
        raise RuntimeError("No Cycles Metal device found")
    out = args.out.absolute()
    out.mkdir(parents=True, exist_ok=False)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    scene.cycles.samples = args.samples
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.use_denoising = True
    width = {"720p": 1280, "1080p": 1920, "4k": 3840}[args.size]
    scene.render.resolution_x = width
    scene.render.resolution_y = width * 9 // 16
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    cube = bpy.data.objects["Cube"]
    metal = bpy.data.materials.new("Anodised")
    if not metal.node_tree:
        metal.use_nodes = True
    shader = metal.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Metallic"].default_value = 0.75
    shader.inputs["Roughness"].default_value = 0.24
    shader.inputs["Base Color"].default_value = (0.045, 0.16, 0.21, 1)
    cube.data.materials.clear()
    cube.data.materials.append(metal)
    edges = cube.modifiers.new("edges", "BEVEL")
    edges.width = 0.16
    edges.segments = 8
    bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, -1.001))
    for xyz, power, size, color in [
        ((-3, 1, 4), 650, 4, (1, 0.8, 0.6)),
        ((2, -4, 2), 360, 2, (0.55, 0.82, 1)),
    ]:
        bpy.ops.object.light_add(type="AREA", location=xyz)
        light = bpy.context.object
        light.rotation_euler = (-light.location).to_track_quat("-Z", "Y").to_euler()
        light.data.energy = power
        light.data.size = size
        light.data.color = color
    dest = out / "studio.png"
    scene.render.filepath = str(dest)
    start = time.monotonic()
    result = bpy.ops.render.render(write_still=True)
    if "FINISHED" not in result or not dest.is_file() or not dest.stat().st_size:
        raise RuntimeError("Render did not complete")
    report = {
        "engine": "Cycles",
        "device": "Metal",
        "version": bpy.app.version_string,
        "size": args.size,
        "samples": args.samples,
        "seconds": round(time.monotonic() - start, 3),
    }
    (out / "timing.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(report)


if __name__ == "__main__":
    main()
