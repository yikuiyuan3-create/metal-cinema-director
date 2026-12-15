"""Render missing transparent ring frames in a fresh Blender session."""

import argparse
import math
import sys
import time
from math import cos, sin, tau
from pathlib import Path

import bpy

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--out", type=Path, required=True)
parser.add_argument("--blades", type=int, required=True, choices=range(24, 65))
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
base = args.out.resolve(strict=True)
count = args.blades
s = bpy.context.scene
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "METAL"
prefs.refresh_devices()
for d in prefs.devices:
    d.use = d.type == "METAL"
if not any(d.use for d in prefs.devices):
    raise RuntimeError("No Cycles Metal device")
s.render.engine = "CYCLES"
s.cycles.device = "GPU"
s.cycles.samples = 5
s.cycles.max_bounces = 3
s.cycles.use_denoising = True
s.cycles.use_adaptive_sampling = False
s.cycles.use_animated_seed = False
s.render.resolution_x = 840
s.render.resolution_y = 840
s.render.resolution_percentage = 100
s.render.image_settings.file_format = "PNG"
s.render.image_settings.color_mode = "RGBA"
s.render.film_transparent = True
s.render.use_persistent_data = True
s.render.fps = 60
s.world.color = (0.28, 0.34, 0.42)
if s.world.node_tree is None:
    s.world.use_nodes = True
s.world.node_tree.nodes["Background"].inputs[0].default_value = (0.46, 0.56, 0.76, 1)
s.world.node_tree.nodes["Background"].inputs[1].default_value = 0.50
s.view_settings.view_transform = "AgX"
s.view_settings.look = "AgX - Medium High Contrast"


def mat(i):
    m = bpy.data.materials.new("Lacquer")
    if m.node_tree is None:
        m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    t = (0.5 + 0.5 * cos(i * tau / count + 1.35)) ** 1.7
    b.inputs["Base Color"].default_value = (
        0.012 + 0.028 * t,
        0.055 + 0.59 * t,
        0.48 + 0.50 * t,
        1,
    )
    b.inputs["Metallic"].default_value = 0.48
    b.inputs["Roughness"].default_value = 0.245
    b.inputs["Coat Weight"].default_value = 0.32
    return m


bpy.ops.object.empty_add(type="PLAIN_AXES")
root = bpy.context.object
items = []
for i in range(count):
    a = i * tau / count
    bpy.ops.mesh.primitive_cube_add(size=2)
    o = bpy.context.object
    o.scale = (0.58, 0.061, 0.87)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    mod = o.modifiers.new("Soft edge", "BEVEL")
    mod.segments = 5
    mod.width = 0.059
    bpy.ops.object.modifier_apply(modifier=mod.name)
    for p in o.data.polygons:
        p.use_smooth = True
    o.modifiers.new("Normal", "WEIGHTED_NORMAL")
    o.data.materials.append(mat(i))
    o.parent = root
    items.append((a, o))


def light(xyz, power, size, c):
    bpy.ops.object.light_add(type="AREA", location=xyz)
    l = bpy.context.object
    l.rotation_euler = (-l.location).to_track_quat("-Z", "Y").to_euler()
    l.data.energy = power
    l.data.size = size
    l.data.color = c


light((-3, -4, 6), 720, 4, (0.96, 0.98, 1))
light((2, 3, 3), 920, 3, (0.74, 0.92, 1))
light((4, -2, 0), 360, 3, (1, 0.91, 0.77))
light((-4, 2, -2), 490, 3, (0.57, 0.76, 1))
bpy.ops.object.camera_add(location=(0, -9, 7))
cam = bpy.context.object
cam.rotation_euler = (-cam.location).to_track_quat("-Z", "Y").to_euler()
s.camera = cam
cam.data.type = "ORTHO"
cam.data.ortho_scale = 5.7


def ease(t):
    return t * t * t * (t * (t * 6 - 15) + 10)


def frame(i):
    u = i / 119
    v = ease(u)
    root.rotation_euler = (
        0.52 - 0.32 * sin(math.pi * u),
        -0.23 + 0.39 * v,
        -0.37 + v * 1.16,
    )
    for a, o in items:
        r = 1.50 + 0.19 * math.sin(math.pi * u)
        o.location = (r * cos(a), r * sin(a), 0.39 * sin(2 * a + 0.6 + 2.2 * v))
        o.rotation_euler = (0.03, 0.21 + 0.29 * sin(2 * a) + a * 1.50 + v * 1.6, a)
    s.render.filepath = str(base / f"{i:03d}.png")
    start = time.monotonic()
    bpy.ops.render.render(write_still=True)
    print("RENDER", i, round(time.monotonic() - start, 3), flush=True)


for i in range(120):
    if not (base / f"{i:03d}.png").is_file():
        frame(i)
