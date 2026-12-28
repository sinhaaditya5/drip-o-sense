"""Studio renders of the full CAD model: hero, front, inside, board close-up, exploded, in use and a turntable.

blender -b --factory-startup -P blender/product.py -- [stills|frames|all] [draft] [shot ...]

Images are written with a transparent background to build/product/, with the screen position of every callout in
callouts.json. tools/annotate.py then adds the backdrop and labels.
"""
import json
import math
import random
import shutil
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scene import PARTS, ROOT, pos  # noqa: E402

DETAIL = ROOT / "hardware/cad/out/detail"
OUT = ROOT / "build/product"
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["stills"]
DRAFT = "draft" in ARGS
ONLY = [a for a in ARGS[1:] if a != "draft"]
REMAINING_ML, RATE = 320, 100  # the reading on the screen: 320 mL at 100 mL/h is 3 h 12 min
FONT = next((p for p in ("/System/Library/Fonts/Supplemental/Arial Bold.ttf",
                         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf") if Path(p).exists()), None)

# Pulled-apart offsets in mm (x right, y up, z front). Small parts move with their main part, plus their own nudge.
SPREAD = {
    "body": (0, 0, -190), "spine": (0, 0, -92), "load_cell": (0, -12, -92), "pole_hook": (0, 24, -92), "bag_link": (0, -28, -92),
    "bag_hook": (0, -40, -92), "pcb": (0, 0, 62), "esp32": (0, 0, 82), "hx711": (0, 0, 80), "battery": (0, 0, -16),
    "charger": (0, -4, 62), "oled": (0, 0, 134), "buzzer": (0, 0, 134), "lid": (0, 0, 186), "screen": (0, 0, 134),
    "led_ok": (0, 0, 214), "led_alarm": (0, 0, 214),
}
NUDGE = {"lens": (0, 0, 24), "button": (0, 0, 24), "lid_screw": (0, 0, 44), "cell_bolt": (0, 34, 0), "link_bolt": (0, 26, 0),
         "pcb_screw": (0, 0, 14), "hook_nut": (0, -40, 0), "hook_collar": (0, -8, 0), "adc_chip": (0, 0, 0)}


# Materials -----------------------------------------------------------------------------------------------------------

def principled(name, colour, metal=0.0, rough=0.4, coat=0.0, bevel=0.0, grain=0.0, glow=0.0, transmission=0.0, ior=1.5):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    b = nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*colour, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = 0.08
    b.inputs["Transmission Weight"].default_value = transmission
    b.inputs["IOR"].default_value = ior
    if glow:
        b.inputs["Emission Color"].default_value = (*colour, 1)
        b.inputs["Emission Strength"].default_value = glow
    normal = None
    if bevel:  # rounds sharp CAD edges in the shading only, so they catch the light
        node = nodes.new("ShaderNodeBevel")
        node.samples, node.inputs["Radius"].default_value = 4, bevel / 100
        normal = node.outputs[0]
    if grain:
        noise, bump = nodes.new("ShaderNodeTexNoise"), nodes.new("ShaderNodeBump")
        noise.inputs["Scale"].default_value = 700
        bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = grain, 0.002
        links.new(noise.outputs[0], bump.inputs["Height"])
        if normal:
            links.new(normal, bump.inputs["Normal"])
        normal = bump.outputs[0]
    if normal:
        links.new(normal, b.inputs["Normal"])
    return mat


def film(name, tint, clear, rough=0.05, haze=0.0):
    """Thin clear plastic or glass: see-through face on, reflective at the edges, no refraction noise."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.remove(nodes["Principled BSDF"])
    see, shine, mix, edge = (nodes.new(n) for n in ("ShaderNodeBsdfTransparent", "ShaderNodeBsdfAnisotropic",
                                                    "ShaderNodeMixShader", "ShaderNodeLayerWeight"))
    see.inputs[0].default_value = (*tint, 1)
    shine.inputs["Color"].default_value = (*tint, 1)
    shine.inputs["Roughness"].default_value = rough
    ramp = nodes.new("ShaderNodeMapRange")
    ramp.inputs["To Min"].default_value, ramp.inputs["To Max"].default_value = 1 - clear, 0.75
    edge.inputs["Blend"].default_value = 0.35
    links.new(edge.outputs["Facing"], ramp.inputs["Value"])
    links.new(ramp.outputs[0], mix.inputs[0])
    links.new(see.outputs[0], mix.inputs[1])
    links.new(shine.outputs[0], mix.inputs[2])
    result = mix
    if haze:  # soft PVC scatters a little light
        soft, result = nodes.new("ShaderNodeBsdfTranslucent"), nodes.new("ShaderNodeMixShader")
        soft.inputs[0].default_value, result.inputs[0].default_value = (*tint, 1), haze
        links.new(mix.outputs[0], result.inputs[1])
        links.new(soft.outputs[0], result.inputs[2])
    links.new(result.outputs[0], nodes["Material Output"].inputs["Surface"])
    return mat


def materials():
    steel = principled("steel", (0.62, 0.64, 0.67), 1, 0.2, bevel=0.5)
    dark = principled("chip", (0.012, 0.012, 0.014), 0, 0.42, bevel=0.15)
    gold = principled("gold", (0.9, 0.62, 0.22), 1, 0.25)
    tin = principled("tin", (0.72, 0.73, 0.75), 1, 0.28, bevel=0.15)
    screw = principled("screw", (0.33, 0.34, 0.37), 1, 0.25, bevel=0.12)
    green = principled("mask", (0.004, 0.075, 0.05), 0, 0.28, 0.6, bevel=0.15)
    ivory = principled("plug", (0.78, 0.74, 0.62), 0, 0.45, bevel=0.2)
    table = {
        "body": principled("shell", (0.78, 0.8, 0.82), 0, 0.42, 0.15, bevel=0.5, grain=0.05),
        "lid": principled("lid", (0.008, 0.095, 0.31), 0, 0.36, 0.35, bevel=0.4, grain=0.04),
        "spine": principled("bracket", (0.45, 0.47, 0.5), 1, 0.32, bevel=0.7, grain=0.05), "bag_link": steel, "pole_hook": steel, "bag_hook": steel,
        "load_cell": principled("anodised", (0.74, 0.75, 0.77), 1, 0.3, bevel=0.5, grain=0.06), "pcb": green, "esp32": tin,
        "hx711": principled("breakout", (0.12, 0.008, 0.02), 0, 0.3, 0.5, bevel=0.15), "battery": principled("wrap", (0.01, 0.17, 0.42), 0, 0.25, 0.7, bevel=0.3),
        "oled": principled("panel", (0.004, 0.005, 0.007), 0, 0.12, 0.5), "screen": principled("oled_off", (0.001, 0.0015, 0.003), 0, 0.1),
        "buzzer": dark, "led_ok": principled("green_led", (0.01, 0.6, 0.12), 0, 0.15, 0.8, glow=1.3),
        "led_alarm": principled("red_led", (0.5, 0.012, 0.01), 0, 0.15, 0.8, glow=0.12),
        "lens": film("lens", (0.93, 0.96, 1), 0.97, 0.02), "button": principled("silicone", (0.8, 0.82, 0.84), 0, 0.55, 0.1, bevel=0.4),
        "hook": steel, "cell_bolt": screw, "link_bolt": screw, "lid_screw": screw, "pcb_screw": tin, "gauge": principled("potting", (0.82, 0.8, 0.72), 0, 0.35, 0.3, bevel=0.3),
        "module_board": principled("module", (0.008, 0.012, 0.03), 0, 0.35, 0.4), "antenna": gold, "module_pads": tin, "adc_chip": dark, "adc_pins": tin,
        "regulator": dark, "regulator_pins": tin, "transistor": dark, "diode": dark, "inductor": principled("ferrite", (0.05, 0.052, 0.056), 0.2, 0.5, bevel=0.3),
        "capacitor": principled("can", (0.7, 0.71, 0.73), 1, 0.3, bevel=0.3), "smd": principled("ceramic", (0.42, 0.3, 0.19), 0, 0.45, bevel=0.12),
        "charger": principled("blue_mask", (0.006, 0.035, 0.16), 0, 0.3, 0.6), "usb_c": tin, "usb_tongue": dark, "charge_chip": dark,
        "cell_cap": tin, "cell_ring": principled("fishpaper", (0.75, 0.76, 0.74), 0, 0.7), "cell_tab": tin,
    }
    for plug in ("cell_plug", "oled_plug", "power_plug", "buzzer_plug"):
        table[plug] = ivory
    return table


def look_up(table, name):
    """Longest prefix wins: lid_screw_3 -> lid_screw, not lid."""
    return table[max((k for k in table if name.startswith(k)), key=len)]


# Scene ---------------------------------------------------------------------------------------------------------------

def smooth(obj, mat, angle=32):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    if obj.type == "MESH":
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(angle))
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    return obj


def studio():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("METAL", "OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.get_devices()
        for device in prefs.devices:
            device.use = True
        scene.cycles.device = "GPU"
        break
    scene.cycles.samples = 24 if DRAFT else 220
    scene.cycles.use_denoising = True
    scene.cycles.transparent_max_bounces = 24
    scene.cycles.max_bounces = 10
    scene.cycles.sample_clamp_indirect = 6
    scene.render.film_transparent = True
    scene.cycles.film_transparent_glass = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    world = bpy.data.worlds.new("w")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value, bg.inputs["Strength"].default_value = (0.42, 0.5, 0.62, 1), 0.5
    rig = bpy.data.objects.new("lights", None)
    scene.collection.objects.link(rig)
    # name, position, size, power, colour: soft key from the left, long strip on the right, blue rim behind
    for name, at, size, watts, colour in (
            ("key", (-3.4, -4.2, 3.6), (2.6, 2.6), 330, (1, 0.965, 0.92)), ("strip", (3.6, -1.6, 0.8), (0.5, 4.6), 190, (0.95, 0.98, 1)),
            ("rim", (2.4, 3.6, 2.6), (2.4, 2.4), 420, (0.5, 0.72, 1)), ("rim2", (-3.6, 2.6, 0.2), (0.8, 4), 220, (0.55, 0.78, 1)),
            ("fill", (0.4, -5.5, -1.8), (4, 2), 60, (1, 1, 1))):
        light = bpy.data.lights.new(name, "AREA")
        light.shape, light.size, light.size_y, light.energy, light.color = "RECTANGLE", *size, watts, colour
        obj = bpy.data.objects.new(name, light)
        obj.location = at
        obj.rotation_euler = (-Vector(at)).to_track_quat("-Z", "Y").to_euler()
        obj.parent, obj.visible_camera = rig, False
        scene.collection.objects.link(obj)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 95
    scene.collection.objects.link(cam)
    scene.camera = cam
    return scene, cam, rig


class Device:
    """All CAD parts plus the printing, traces and wires. Everything knows which main part it moves with."""

    def __init__(self):
        self.items = {}  # name -> (object, main part)
        self.table = materials()
        moves = json.loads((DETAIL / "moves_with.json").read_text())
        for path in [*sorted(PARTS.glob("*.stl")), *sorted(DETAIL.glob("*.stl"))]:
            bpy.ops.wm.stl_import(filepath=str(path))
            obj = bpy.context.selected_objects[0]
            obj.rotation_euler, obj.scale = (math.radians(90), 0, 0), (0.01,) * 3
            self.add(path.stem, smooth(obj, look_up(self.table, path.stem)), moves.get(path.stem, path.stem))
        self.printing()
        self.traces()
        self.wires()

    def add(self, name, obj, follows):
        obj.name = name
        self.items[name] = (obj, follows)
        obj["home"] = list(obj.location)
        return obj

    def text(self, follows, body, x, y, z, size, mat, align="CENTER", turn=0):
        curve = bpy.data.curves.new("print", "FONT")
        curve.body, curve.size, curve.align_x, curve.align_y = body, size / 100, align, "CENTER"
        if FONT:
            curve.font = bpy.data.fonts.load(FONT, check_existing=True)
        obj = bpy.data.objects.new("print", curve)
        bpy.context.scene.collection.objects.link(obj)
        obj.location, obj.rotation_euler = pos(x, y, z), (math.radians(90), math.radians(-turn), 0)
        obj.data.materials.append(mat)
        return self.add(f"print_{len(self.items)}", obj, follows)

    def plate(self, follows, x0, y0, x1, y1, z, mat):
        mesh = bpy.data.meshes.new("plate")
        mesh.from_pydata([pos(x0, y0, z), pos(x1, y0, z), pos(x1, y1, z), pos(x0, y1, z)], [], [(0, 1, 2, 3)])
        obj = bpy.data.objects.new("plate", mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.data.materials.append(mat)
        return self.add(f"plate_{len(self.items)}", obj, follows)

    def line(self, follows, points, radius, mat, smooth_path=False, name="line", sides=3):
        curve = bpy.data.curves.new(name, "CURVE")
        curve.dimensions, curve.bevel_depth, curve.use_fill_caps, curve.bevel_resolution = "3D", radius / 100, True, sides
        spline = curve.splines.new("BEZIER" if smooth_path else "POLY")
        if smooth_path:
            spline.bezier_points.add(len(points) - 1)
            for p, xyz in zip(spline.bezier_points, points):
                p.co, p.handle_left_type, p.handle_right_type = pos(*xyz), "AUTO", "AUTO"
        else:
            spline.points.add(len(points) - 1)
            for p, xyz in zip(spline.points, points):
                p.co = (*pos(*xyz), 1)
        obj = bpy.data.objects.new(name, curve)
        bpy.context.scene.collection.objects.link(obj)
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.convert(target="MESH")  # Blender pads the bounds of curves, which would spoil the framing
        return self.add(f"{name}_{len(self.items)}", smooth(bpy.context.object, mat, 50), follows)

    def printing(self):
        white = principled("ink", (0.85, 0.89, 0.94), 0, 0.5)
        faint = principled("ink2", (0.38, 0.52, 0.72), 0, 0.5)
        lit = principled("pixels", (0.36, 0.9, 1.0), 0, 0.5, glow=3.2)
        dim = principled("pixels2", (0.1, 0.34, 0.42), 0, 0.5, glow=1.0)
        z = 34.24
        minutes = round(REMAINING_ML / RATE * 60)
        self.text("screen", f"{REMAINING_ML} mL", 0, 95.0, z, 6.2, lit)
        self.text("screen", f"{RATE} mL/h", -11.8, 88.6, z, 2.7, lit, "LEFT")
        self.text("screen", f"{minutes // 60} h {minutes % 60:02d} min", 11.8, 88.6, z, 2.7, lit, "RIGHT")
        self.plate("screen", -11.8, 84.2, 11.8, 85.9, z - 0.02, dim)
        self.plate("screen", -11.8, 84.2, -11.8 + 23.6 * REMAINING_ML / 500, 85.9, z, lit)
        bezel = principled("bezel", (0.002, 0.003, 0.005), 0, 0.3)  # black print on the back of the lens
        for x0, y0, x1, y1 in ((-17.4, 79.1, 17.4, 82), (-17.4, 100, 17.4, 102.9), (-17.4, 82, -14, 100), (14, 82, 17.4, 100)):
            self.plate("lid", x0, y0, x1, y1, 34.83, bezel).name = "lens_print"
        z = 36.04
        self.text("lid", "Drip-Sense", 0, 41, z, 9.5, white)
        self.text("lid", "IV BAG MONITOR", 0, 32.5, z, 3.1, faint)
        self.text("lid", "PROTOTYPE  \u00b7  NOT FOR PATIENT USE", 0, 14, z, 2.7, white)
        for body, x in (("OK", -14), ("ALARM", 0), ("SILENCE", 18)):
            self.text("lid", body, x, 57.2, z, 2.4, white)
        silk = principled("silk", (0.8, 0.84, 0.82), 0, 0.6)
        for body, x, y, size, side in (("DRIP-SENSE", -29, 115.2, 2.0, "LEFT"), ("CONCEPT", -29, 112.4, 1.4, "LEFT"), ("LOAD CELL", 4.2, 64.0, 1.3, "CENTER"),
                                       ("OLED", 3.2, 82.0, 1.3, "CENTER"), ("BAT", 18.4, 78.0, 1.3, "CENTER"), ("BUZZER", 17.2, 117, 1.2, "CENTER"), ("3V3", -25.8, 86.0, 1.2, "CENTER")):
            self.text("pcb", body, x, y, 10.2, size, silk, side)  # just above the tracks
        etched = principled("etch", (0.2, 0.21, 0.23), 1, 0.45)
        self.text("esp32", "ESP32", 0, 102.5, 13.23, 3.4, etched)
        self.text("esp32", "WROOM-32", 0, 98.6, 13.23, 2.1, etched)
        self.text("hx711", "HX711", -22, 66, 13.43, 2.2, principled("mark", (0.4, 0.4, 0.42), 0, 0.5))
        self.text("hx711", "24-BIT ADC", -22, 61.2, 11.83, 1.1, silk)
        self.text("battery", "18650  3000 mAh  3.7 V", 38, 77, 23.2, 3.0, white, turn=90)
        self.text("load_cell", "5 kg", 33.5, 33, 24.38, 4.2, principled("engrave", (0.05, 0.05, 0.06), 0, 0.6))

    def traces(self):
        copper = principled("track", (0.012, 0.2, 0.125), 0, 0.3, 0.6)
        gold = principled("via", (0.85, 0.6, 0.25), 1, 0.3)
        z = 10.0
        for path, count, dx, dy in (
                ([(-10, 100), (-14, 100), (-19, 95), (-19, 75), (-21, 73)], 6, -0.9, 0.0), ([(-6, 90), (-6, 80), (-1, 75), (-1, 61)], 6, 1.1, 0.0),
                ([(10, 98), (13, 98), (20, 91), (20, 77)], 5, 0.0, -1.1), ([(10, 107), (12, 107), (16, 111)], 2, 0.0, 1.0),
                ([(-13, 62), (-10, 62), (-3, 55)], 4, 0.0, 1.2), ([(-26, 79), (-32, 79), (-34, 77), (-34, 60), (-31, 57), (12, 57), (18, 63), (18, 71)], 4, 0.0, -0.9),
                ([(-27, 97), (-27, 101), (-21, 107), (-12, 107)], 4, 0.9, 0.0)):
            for i in range(count):
                self.line("pcb", [(x + dx * i, y + dy * i, z) for x, y in path], 0.17, copper, name="track")
        rng = random.Random(7)
        for _ in range(46):
            x, y = rng.uniform(-33, 24), rng.uniform(55, 115)
            self.line("pcb", [(x, y, 9.99), (x, y, 10.05)], 0.32, gold, name="via")

    def wires(self):
        """Hidden in the exploded view, where they would stretch."""
        colours = {"red": (0.6, 0.012, 0.01), "black": (0.012, 0.012, 0.014), "green": (0.01, 0.3, 0.06), "white": (0.75, 0.76, 0.76)}
        mats = {k: principled(f"wire_{k}", v, 0, 0.4, 0.2) for k, v in colours.items()}
        for i, colour in enumerate(("red", "black", "green", "white")):
            self.line("wire", [(12.5, 40.3, 16 + 1.3 * i), (16 + i * 0.6, 44, 20 + i), (12 + i, 49.5, 21 + i), (6 - 1.2 * i + 4, 53, 19), (1.2 + 2 * i, 57.7, 13.5)],
                      0.55, mats[colour], True, "wire")
        for i, colour in enumerate(("red", "black")):
            y = 110.4 if i == 0 else 44.3
            mid = [(31, 112, 24), (26.5, 100, 23), (25, 84, 20)] if i == 0 else [(33, 45, 24.6), (27.4, 52, 24), (25, 64, 21)]
            self.line("wire", [(38, y, 23.4), *mid, (17.4 + 2 * i, 73.7, 13.5)], 0.75, mats[colour], True, "wire")
            self.line("wire", [(-27 + 4 * i, 19, 14), (-27 + 4 * i, 25, 9.4), (-20 + 3 * i, 40, 5.5), (4 + 3 * i, 49, 5), (12 + i, 60, 6)], 0.65, mats[colour], True, "wire")

    # Posing

    def spread(self, amount):
        for name, (obj, follows) in self.items.items():
            move = Vector(SPREAD.get(follows, (0, 0, 0)))
            for key, extra in NUDGE.items():
                if (obj.name if obj.name.startswith("lens_print") else name).startswith(key):
                    move += Vector(extra)
            obj.location = Vector(obj["home"]) + pos(*(move * amount))
            if follows == "wire":
                obj.hide_render = amount > 0.01

    def show(self, hidden=()):
        for obj, follows in self.items.values():
            obj.hide_render = follows in hidden

    def visible(self):
        return [obj for obj, _ in self.items.values() if not obj.hide_render]

    def anchor(self, follows, x, y, z, nudge=(0, 0, 0), amount=0.0):
        return pos(x, y, z) + pos(*((Vector(SPREAD.get(follows, (0, 0, 0))) + Vector(nudge)) * amount))


# Pole and bag --------------------------------------------------------------------------------------------------------


def pouch(cx, y0, y1, width, depth, level=None, inset=0.0, n=72):
    """A welded bag: fat in the middle, flat at the seams, with soft creases near the top. `level` cuts it flat for the liquid."""
    height = y1 - y0
    top = level if level is not None else 1.0
    rows = []
    for j in range(n + 1):
        v = j / n * top
        # half width: narrower at the shoulders and at the port
        s = 1 - 0.10 * max(0, (0.1 - v) / 0.1) ** 2 - 0.12 * max(0, (v - 0.9) / 0.1) ** 2
        half = width / 2 * s - inset
        across = max(0.0, 1 - abs(2 * v - 0.92) ** 3.4) ** 0.6  # most liquid sits low
        front, back = [], []
        for i in range(n + 1):
            u = 2 * i / n - 1
            fat = depth / 2 * across * (1 - 0.32 * v) * max(0.0, 1 - abs(u) ** 2.6) ** 0.62
            crease = 0.7 * math.sin(9 * u + 2.2 * v) * math.exp(-((v - 0.88) / 0.09) ** 2) + 0.35 * math.sin(14 * u - 3 * v) * math.exp(-(v / 0.09) ** 2)
            fat = max(0.0, fat + crease * (1 - u * u) - inset)
            front.append(pos(cx + u * half, y0 + inset + v * (height - 2 * inset), 18 + fat + 0.15))
            back.append(pos(cx + u * half, y0 + inset + v * (height - 2 * inset), 18 - fat - 0.15))
        rows.append(front + back[::-1])
    ring = 2 * (n + 1)
    verts = [p for row in rows for p in row]
    faces = [(j * ring + i, j * ring + (i + 1) % ring, (j + 1) * ring + (i + 1) % ring, (j + 1) * ring + i) for j in range(n) for i in range(ring)]
    faces += [tuple(reversed(range(ring))), tuple(range(n * ring, (n + 1) * ring))]
    mesh = bpy.data.meshes.new("pouch")
    mesh.from_pydata(verts, [], faces)
    obj = bpy.data.objects.new("pouch", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def pole_and_bag(device):
    """Set dressing, placed so every contact is real: arm inside the pole hook, loop over the bag hook, tab on the loop."""
    made = []
    before = set(bpy.context.scene.objects)
    steel = principled("pole", (0.6, 0.62, 0.65), 1, 0.22)
    pvc, clear = film("pvc", (0.88, 0.96, 1.0), 0.93, 0.1, 0.1), film("clear", (0.9, 0.96, 0.98), 0.82, 0.06)
    water = principled("saline", (0.55, 0.86, 0.96), 0, 0.02, transmission=0.9, ior=1.2)
    ink = principled("bagink", (0.75, 0.88, 0.97), 0, 0.5, glow=0.25)
    cx = -9
    x, y, z = -13, 158.4, 18
    device.line("set", [(x - 100, y, z - 100), (x, y, z), (x + 26, y, z + 26), (x + 34, y + 4, z + 34), (x + 36, y + 14, z + 36)], 3.5, steel, name="arm", sides=10)
    device.line("set", [(x - 100, 178, z - 100), (x - 100, -900, z - 100)], 9, steel, name="pole", sides=14)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.105, location=pos(x - 100, 178, z - 100))
    device.add("finial", smooth(bpy.context.object, steel), "set")
    bpy.ops.mesh.primitive_torus_add(major_radius=0.09, minor_radius=0.014, location=pos(cx, -33, 18), rotation=(0, math.radians(90), 0), major_segments=64)
    device.add("loop", smooth(bpy.context.object, principled("loop", (0.75, 0.8, 0.84), 0, 0.3, 0.4)), "set")
    # Welded tab with a hole for the loop
    bpy.ops.mesh.primitive_cylinder_add(radius=0.075, depth=0.012, location=pos(cx, -47, 18), rotation=(math.radians(90), 0, 0), vertices=64)
    tab = bpy.context.object
    tab.scale = (1.9, 1.35, 1)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.038, depth=0.1, location=pos(cx, -45, 18), rotation=(math.radians(90), 0, 0), vertices=48)
    hole = bpy.context.object
    cut = tab.modifiers.new("hole", "BOOLEAN")
    cut.object, cut.operation, hole.hide_render = hole, "DIFFERENCE", True
    device.add("tab", smooth(tab, clear), "set")
    device.add("bag", smooth(pouch(cx, -222, -54, 104, 38), pvc, 60), "set")
    device.add("saline", smooth(pouch(cx, -222, -54, 104, 38, level=REMAINING_ML / 500 * 0.86, inset=1.2), water, 60), "set")
    front = 38.6
    device.text("set", "0.9% SODIUM CHLORIDE", cx, -76, 33.5, 5.4, ink)
    device.text("set", "500 mL", cx, -86, 35, 7.6, ink)
    for k in range(1, 5):
        yy = -222 + 168 * 0.86 * k / 5
        device.plate("set", cx + 22, yy - 0.35, cx + 34, yy + 0.35, front, ink)
        device.text("set", str(100 * k), cx + 20, yy, front, 5, ink, "RIGHT")
    def pipe(y0, y1, r, mat, name):
        device.line("set", [(cx, y0, 18), (cx, y1, 18)], r, mat, name=name, sides=12)
    pipe(-220, -233, 4.5, clear, "port")
    pipe(-231, -238, 7.5, principled("spike", (0.75, 0.82, 0.86), 0, 0.35, 0.3), "spike")
    pipe(-238, -282, 8.2, clear, "chamber")
    pipe(-264, -281.4, 7.4, water, "chamber_liquid")
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.021, location=pos(cx, -250, 18))
    drop = smooth(bpy.context.object, water)
    drop.scale = (1, 1, 1.35)
    device.add("drop", drop, "set")
    pipe(-282, -288, 5, principled("cap", (0.02, 0.2, 0.6), 0, 0.35, 0.3), "cap")
    device.line("set", [(cx, -286, 18), (cx, -304, 18), (cx + 3, -330, 20), (cx + 12, -420, 26), (cx - 6, -560, 30), (cx + 20, -760, 30)], 2.1, clear, True, "tubing")
    for o in set(bpy.context.scene.objects) - before:
        made.append(o)
    return made


# Camera --------------------------------------------------------------------------------------------------------------

def points_of(objs):
    graph = bpy.context.evaluated_depsgraph_get()
    out = []
    for o in objs:
        ev = o.evaluated_get(graph)
        out += [ev.matrix_world @ Vector(c) for c in ev.bound_box]
    return out


def frame(scene, cam, rig, objs, azimuth, elevation, box=(0.06, 0.06, 0.94, 0.94)):
    """Point the camera so the objects fill `box` (left, bottom, right, top as fractions of the picture)."""
    a, e = math.radians(azimuth), math.radians(elevation)
    back = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    pts = points_of(objs)
    target = sum(pts, Vector()) / len(pts)
    cam.rotation_euler = (-back).to_track_quat("-Z", "Y").to_euler()
    right, up = cam.rotation_euler.to_matrix() @ Vector((1, 0, 0)), cam.rotation_euler.to_matrix() @ Vector((0, 1, 0))
    distance = 12.0
    for _ in range(30):
        cam.location = target + back * distance
        bpy.context.view_layer.update()
        seen = [world_to_camera_view(scene, cam, p) for p in pts]
        x0, x1 = min(p.x for p in seen), max(p.x for p in seen)
        y0, y1 = min(p.y for p in seen), max(p.y for p in seen)
        zoom = max((x1 - x0) / (box[2] - box[0]), (y1 - y0) / (box[3] - box[1]))
        wide = distance * cam.data.sensor_width / cam.data.lens
        tall = wide * scene.render.resolution_y / scene.render.resolution_x
        if scene.render.resolution_y > scene.render.resolution_x:
            tall = distance * cam.data.sensor_width / cam.data.lens
            wide = tall * scene.render.resolution_x / scene.render.resolution_y
        target += right * ((x0 + x1) / 2 - (box[0] + box[2]) / 2) * wide + up * ((y0 + y1) / 2 - (box[1] + box[3]) / 2) * tall
        distance *= zoom
    rig.location, rig.rotation_euler = target, (0, 0, a - math.radians(20))  # lights follow the camera


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    scene, cam, rig = studio()
    dev = Device()
    file = OUT / "callouts.json"
    callouts = json.loads(file.read_text()) if file.exists() else {}

    def shoot(name, w, h, marks=()):
        scale = 0.5 if DRAFT else 1
        scene.render.resolution_x, scene.render.resolution_y = int(w * scale), int(h * scale)
        scene.render.filepath = str(OUT / f"{name}.png")
        bpy.context.view_layer.update()
        spots = []
        for label, point in marks:
            p = world_to_camera_view(scene, cam, point)
            spots.append([label, round(p.x, 4), round(1 - p.y, 4)])
        callouts[name] = spots
        file.write_text(json.dumps(callouts, indent=1) + "\n")
        if ONLY and name not in ONLY:
            return
        bpy.ops.render.render(write_still=True)

    def view(w, h, azimuth, elevation, box, objs=None):
        scene.render.resolution_x, scene.render.resolution_y = w, h
        frame(scene, cam, rig, objs or dev.visible(), azimuth, elevation, box)

    lid_side = ("lid", "oled", "screen", "buzzer", "led_ok", "led_alarm")
    if ARGS[0] in ("stills", "all"):
        view(1600, 1600, 30, 12, (0.08, 0.06, 0.92, 0.94))
        shoot("hero", 1600, 1600)
        screen = [o for o, f in dev.items.values() if f in ("screen", "led_ok", "led_alarm")] + [dev.items["button"][0]]
        view(1600, 1000, 24, 10, (0.24, 0.14, 0.76, 0.86), screen)
        shoot("screen", 1600, 1000)

        dev.show(lid_side)
        at = lambda part, *xyz: (dev.anchor(part, *xyz))
        view(1600, 1200, 13, 9, (0.28, 0.07, 0.72, 0.87))
        shoot("inside", 1600, 1200, [
            ("Pole hook, stainless steel", at("pole_hook", -25, 158, 21)), ("Metal spine carries the load", at("spine", -43, 100, 24)),
            ("HX711 24-bit ADC", at("hx711", -25, 65, 13.4)), ("Strain gauges, sealed", at("load_cell", -4, 40.5, 20)), ("USB-C charging, faces down", at("charger", -25, 5, 16.8)),
            ("ESP32 controller with Wi-Fi", at("esp32", 5, 105, 13.2)), ("18650 cell, 3000 mAh", at("battery", 38, 95, 23)),
            ("5 kg load cell", at("load_cell", 20, 33, 24.4)), ("Bag link, free of the case", at("bag_link", 27, 12, 24)), ("Bag hook", at("bag_hook", -9, -29, 21))])
        board = [o for o, f in dev.items.values() if f in ("pcb", "esp32", "hx711")]
        view(1600, 1000, -24, 24, (0.13, 0.02, 0.87, 0.98), board)
        shoot("board", 1600, 1000)
        dev.show()

        dev.spread(1)
        view(2000, 1125, 57, 17, (0.03, 0.13, 0.97, 0.815))
        far = lambda part, x, y, z, nudge=(0, 0, 0): dev.anchor(part, x, y, z, nudge, 1)
        shoot("exploded", 2000, 1125, [
            ("Lid screws", far("lid", 42.5, 132.5, 36, NUDGE["lid_screw"])), ("Display lens", far("lid", 10, 103, 36, NUDGE["lens"])),
            ("Front cover", far("lid", 30, 137, 36)), ("Buzzer", far("buzzer", 28, 131, 33)), ("Battery", far("battery", 38, 52, 23)),
            ("Main board", far("pcb", 0, 117.6, 10)), ("Pole hook", far("pole_hook", -13, 172, 18)), ("Case", far("body", 30, 140, 10)),
            ("Silence button", far("lid", 18, 61, 37, NUDGE["button"])), ("Status lights", far("led_alarm", 0, 63, 37)), ("OLED screen", far("oled", 14, 77.5, 30)),
            ("Charging board", far("charger", -16, 5, 13)), ("Bag hook", far("bag_hook", -9, -29, 21)), ("Load cell", far("load_cell", 40, 29, 22)), ("Steel spine", far("spine", 5, 131, 23))])
        dev.spread(0)

    if ARGS[0] in ("frames", "all") and (not ONLY or "turntable" in ONLY):
        frames = OUT / "frames"
        frames.mkdir(exist_ok=True)
        scene.cycles.samples = 16 if DRAFT else 48
        dev.spread(1)
        view(960, 720, 57, 17, (0.03, 0.05, 0.97, 0.95))
        far_target, far_loc = Vector(rig.location), (cam.location - rig.location).length
        dev.spread(0)
        view(960, 720, 57, 17, (0.05, 0.06, 0.95, 0.94))
        near_target, near_loc = Vector(rig.location), (cam.location - rig.location).length
        for old in frames.glob("*.png"):
            old.unlink()
        total, last = 96, None
        for f in range(0, total, 12 if DRAFT else 1):
            u = f / total
            # One full turn while closed, then open, hold and close at the angle that shows every layer.
            ease = lambda lo, hi: (lambda t: t * t * (3 - 2 * t))(min(1, max(0, (u - lo) / (hi - lo))))
            amount = ease(0.46, 0.64) - ease(0.84, 0.99)
            if last and amount == 1 and last[1] == 1:  # nothing moves while it is held open
                shutil.copy(last[0], frames / f"{f:04d}.png")
                continue
            dev.spread(amount)
            azimuth = math.radians(25 + 360 * ease(0.0, 0.46) + 32 * amount)
            elevation = math.radians(15 + 2 * amount)
            target, distance = near_target.lerp(far_target, amount), near_loc + (far_loc - near_loc) * amount
            back = Vector((math.sin(azimuth) * math.cos(elevation), -math.cos(azimuth) * math.cos(elevation), math.sin(elevation)))
            cam.location, cam.rotation_euler = target + back * distance, (-back).to_track_quat("-Z", "Y").to_euler()
            rig.location, rig.rotation_euler = target, (0, 0, azimuth - math.radians(20))
            scene.render.resolution_x, scene.render.resolution_y = 960, 720
            scene.render.filepath = str(frames / f"{f:04d}.png")
            bpy.ops.render.render(write_still=True)
            last = (frames / f"{f:04d}.png", amount)
        dev.spread(0)
        scene.cycles.samples = 24 if DRAFT else 220

    if ARGS[0] in ("stills", "all"):
        pole_and_bag(dev)
        core = [o for n, (o, f) in dev.items.items() if not n.startswith(("pole", "arm", "tubing", "print")) or n == "pole_hook"]
        view(1200, 1600, 24, 6, (0.2, 0.1, 0.9, 0.95), core)
        shoot("in_use", 1200, 1600)
        view(2400, 1000, 24, 6, (0.6, -0.42, 0.95, 0.9), core)
        shoot("banner", 2400, 1000)
        if not DRAFT:
            bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "blender/drip_sense.blend"), compress=True)


if __name__ == "__main__":
    main()
