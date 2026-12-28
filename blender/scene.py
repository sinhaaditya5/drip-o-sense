"""Shared by the Blender scripts: the main CAD parts with simple materials, and CAD to Blender coordinates.

The README renders are made by product.py; web.py exports the model for the web pages.
"""
import math
import pathlib

import bpy
from mathutils import Vector

ROOT = pathlib.Path(__file__).resolve().parents[1]
PARTS = ROOT / "hardware/cad/out/parts"

# colour, metallic, roughness, pulled-apart offset in mm (x right, y up, z front)
LOOK = {
    "body": ((0.72, 0.75, 0.8), 0, 0.45, (0, 0, -55)), "lid": ((0.02, 0.16, 0.38), 0, 0.4, (0, 0, 95)),
    "spine": ((0.5, 0.51, 0.53), 1, 0.35, (-60, 0, 0)), "pole_hook": ((0.6, 0.62, 0.65), 1, 0.25, (0, 48, 0)),
    "bag_hook": ((0.6, 0.62, 0.65), 1, 0.25, (0, -48, 0)), "bag_link": ((0.5, 0.51, 0.53), 1, 0.35, (0, -25, 0)),
    "load_cell": ((0.7, 0.71, 0.73), 1, 0.3, (0, -14, 30)), "pcb": ((0.005, 0.12, 0.04), 0, 0.4, (0, 0, 30)),
    "esp32": ((0.25, 0.26, 0.28), 0.8, 0.4, (0, 0, 52)), "hx711": ((0.02, 0.02, 0.025), 0, 0.5, (0, 0, 52)),
    "battery": ((0.01, 0.05, 0.3), 0.2, 0.35, (34, 0, 45)), "oled": ((0.02, 0.02, 0.02), 0, 0.5, (0, 0, 68)),
    "screen": ((0.02, 0.35, 0.42), 0, 0.1, (0, 0, 120)), "buzzer": ((0.015, 0.015, 0.015), 0, 0.4, (0, 28, 108)),
    "led_ok": ((0.02, 0.6, 0.1), 0, 0.2, (0, 0, 125)), "led_alarm": ((0.7, 0.02, 0.01), 0, 0.2, (0, 0, 125)),
}


def material(name, colour, metallic=0.0, rough=0.5, alpha=1.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*colour, 1)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Alpha"].default_value = alpha
    if alpha < 1:
        mat.surface_render_method = "BLENDED"
    return mat


def pos(x, y, z):
    """CAD (y up) to Blender (z up)."""
    return Vector((x, -z, y)) / 100


def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 64
    scene.cycles.use_denoising = True
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"  # keeps the light backdrop light
    world = bpy.data.worlds.new("w")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.8, 0.83, 0.86, 1)
    bg.inputs["Strength"].default_value = 0.8
    for energy, rot in ((2.2, (50, 0, 35)), (0.8, (65, 0, -60))):
        light = bpy.data.lights.new("sun", "SUN")
        light.energy, light.angle = energy, math.radians(20)
        obj = bpy.data.objects.new("sun", light)
        obj.rotation_euler = [math.radians(a) for a in rot]
        scene.collection.objects.link(obj)
    rig = bpy.data.objects.new("rig", None)
    scene.collection.objects.link(rig)
    parts = {}
    for name, (colour, metallic, rough, _) in LOOK.items():
        bpy.ops.wm.stl_import(filepath=str(PARTS / f"{name}.stl"))
        obj = bpy.context.selected_objects[0]
        obj.name = name
        # STL is y-up in millimetres.
        obj.rotation_euler = (math.radians(90), 0, 0)
        obj.scale = (0.01, 0.01, 0.01)
        obj.data.materials.clear()
        obj.data.materials.append(material(name, colour, metallic, rough))
        obj.parent = rig
        parts[name] = obj
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 70
    scene.collection.objects.link(cam)
    scene.camera = cam
    return scene, rig, parts, cam
