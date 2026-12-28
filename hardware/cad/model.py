"""Parametric CAD of the monitor (build123d). Dimensions come from design/params.json and are nominal.

Load path, all metal: pole hook -> spine strap -> load cell fixed end -> free end -> bag link -> bag hook.
The printed case hangs off the spine and carries none of the bag's weight.
Axes: x right, y up, z front. Units mm.
"""
import itertools
import json
import math
import pathlib
import shutil

from build123d import (Align, Axis, Box, BuildLine, CenterArc, Color, Compound, Cylinder, ExportDXF, ExportSVG,
                       LineType, Pos, RegularPolygon, Rot, Circle, Plane, Sphere, export_step, export_stl, extrude,
                       fillet, sweep)

ROOT = pathlib.Path(__file__).resolve().parents[2]
P = json.loads((ROOT / "design/params.json").read_text())
CASE, CELL, HOOK = P["enclosure"], P["loadcell"], P["hook"]
W, H, D, T = CASE["width"], CASE["height"], CASE["depth"], CASE["wall"]
MID = D / 2
CELL_Y = 33.0  # load cell centre height
LO = (Align.MIN, Align.MIN, Align.MIN)


def box(x0, y0, z0, x1, y1, z1):
    return Pos(x0, y0, z0) * Box(x1 - x0, y1 - y0, z1 - z0, align=LO)


def rod(x, y0, y1, r):
    return Pos(x, (y0 + y1) / 2, MID) * Rot(90, 0, 0) * Cylinder(r, y1 - y0)


def hook(cx, cy, start, size):
    """Rod bent in the x-y plane."""
    with BuildLine() as path:
        CenterArc((cx, cy, MID), HOOK["bend_r"], start, size)
    line = path.wires()[0]
    face = Plane(origin=line @ 0, z_dir=line % 0) * Circle(HOOK["rod_d"] / 2)
    return sweep(face, path=line)


def axle(x, y, z, r, length, axis="y"):
    """A cylinder centred at a point, along one axis."""
    turn = {"x": Rot(0, 90, 0), "y": Rot(90, 0, 0), "z": Rot(0, 0, 0)}[axis]
    return Pos(x, y, z) * turn * Cylinder(r, length)


CELL_X = 0.5  # load cell centre; its fixed end stops 0.5 mm short of the spine
CELL_BOLTS = (-35.0, -28.0)  # M4, fixed end, up into the spine shelf
SHELF = 5.5  # bracket thickness over the load cell: with 4 mm the bolt holes cut the safety factor to 2.5
LINK_BOLT = 27.0  # M5, free end, down into the bag link
PCB_BOLTS = [(x, y) for x in (-33, 23) for y in (56, 114)]
LID_BOLTS = [(x, y) for x in (-42.5, 42.5) for y in (7.5, 132.5)]
GRILLE = [(28, 126)] + [(28 + 3.4 * math.cos(math.radians(a)), 126 + 3.4 * math.sin(math.radians(a))) for a in range(0, 360, 60)]
USB_X, USB_Z = -25.0, 15.2  # charging socket, facing down so drips run off it
BUTTON = (18, 66)


def load_cell():
    half, hy = CELL["length"] / 2, CELL["height"] / 2
    cx = CELL_X
    bar = box(cx - half, CELL_Y - hy, MID - CELL["width"] / 2, cx + half, CELL_Y + hy, MID + CELL["width"] / 2)
    for x in (cx - 9, cx + 9):  # binocular holes and the slot between them
        bar -= Pos(x, CELL_Y, MID) * Cylinder(4.5, CELL["width"] + 2)
    bar -= box(cx - 9, CELL_Y - 2, MID - 8, cx + 9, CELL_Y + 2, MID + 8)
    for x in CELL_BOLTS:
        bar -= axle(x, CELL_Y, MID, 2, 20)
    return bar - axle(LINK_BOLT, CELL_Y, MID, 2.6, 20)


def build():
    """The 16 main parts. Their names are used by the FEM, Blender and the web viewer."""
    hw = W / 2
    hy = CELL["height"] / 2
    shell = box(-hw, 0, 0, hw, H, D - T)
    shell = fillet(shell.edges().filter_by(Axis.Z), 6)
    shell = fillet(shell.faces().sort_by(Axis.Z)[0].edges(), 2)
    shell -= box(-hw + T, T, T, hw - T, H - T, D)
    shell -= box(21, -1, MID - 7, 33, T + 1, MID + 7)  # bag link passes through
    shell -= box(-6, H - T - 1, MID - 7, 6, H + 1, MID + 7)  # spine passes through
    shell -= fillet(box(USB_X - 5, -1, USB_Z - 2.2, USB_X + 5, T + 1, USB_Z + 2.2).edges().filter_by(Axis.Y), 2)
    for x, y in PCB_BOLTS:
        shell += Pos(x, y, T + 3) * Cylinder(3.2, 6) - Pos(x, y, T + 3) * Cylinder(1.0, 6.2)
    outer = fillet(box(-hw, 0, 0, hw, H, D).edges().filter_by(Axis.Z), 6)
    for x, y in LID_BOLTS:  # bosses grow out of the corners, ahead of the spine
        reach = 7 if x > 0 else -7
        post = Pos(x, y, 29.3) * Cylinder(4.2, 8.6)
        post += box(min(x, x + reach), min(y, y + (7 if y > 70 else -7)), 25, max(x, x + reach), max(y, y + (7 if y > 70 else -7)), D - T)
        shell += (post & outer) - Pos(x, y, 30) * Cylinder(1.25, 8)

    lid = fillet(box(-hw, 0, D - T, hw, H, D).edges().filter_by(Axis.Z), 6)
    lid = fillet(lid.faces().sort_by(Axis.Z)[-1].edges(), 1.1)
    lid -= box(-15, 81, D - T - 1, 15, 101, D + 1)  # display window
    lid -= fillet(box(-18, 78.5, D - 1.2, 18, 103.5, D + 1).edges().filter_by(Axis.Z), 2.5)  # lens recess
    for x, y in GRILLE:
        lid -= Pos(x, y, D) * Cylinder(1.0, 8)
    for x in (-14, 0):
        lid -= Pos(x, 66, D) * Cylinder(3.1, 8)
    lid -= Pos(*BUTTON, D) * Cylinder(5.4, 8)
    for x, y in LID_BOLTS:
        lid -= Pos(x, y, D) * Cylinder(1.6, 8) + Pos(x, y, D) * Cylinder(3.0, 2.8)

    # Spine: down the left side from the pole hook to the load cell's fixed end.
    spine = box(-46.5, CELL_Y - hy - 4, 3, -40, H - T - 4, MID + 6)  # 6.5 mm: 4 mm flexed 1.8 mm in FEM
    spine += box(-46.5, H - T - 10, MID - 5, 5, H - T - 4, MID + 5)
    spine += box(-40, CELL_Y + hy, MID - 6, -23, CELL_Y + hy + SHELF, MID + 6)
    for x in CELL_BOLTS:
        spine -= axle(x, CELL_Y + hy + SHELF / 2, MID, 2.2, 8)

    pole_hook = rod(0, H - T - 6, H + 14, 5) + Pos(-13, H + 14, MID) * _bent(13, 5, 0, 215)
    tip = math.radians(215)
    pole_hook += Pos(-13 + 13 * math.cos(tip), H + 14 + 13 * math.sin(tip), MID) * Sphere(5)
    bag_link = box(22, -6, MID - 6, 32, CELL_Y - hy, MID + 6)  # from the free end
    bag_link += box(0, -6, MID - 6, 32, -1, MID + 6)
    bag_link -= axle(LINK_BOLT, CELL_Y - hy - 6, MID, 2.1, 12.2)
    bag_hook = rod(0, -20, -3, HOOK["rod_d"] / 2) + hook(-HOOK["bend_r"], -20, -215, 215)

    # A bare 18650 cell with wrap: 3000 mAh really does need this much room.
    battery = fillet(axle(38, 77, 14, 9.1, 65).edges(), 0.8)
    oled = box(-17, 77, 29, 17, 107, 30.6) + box(-14.5, 81.5, 30.6, 14.5, 100.5, D - T)
    dome = lambda x: Pos(x, 66, D - 1) * Cylinder(2.95, 3) + Pos(x, 66, D + 0.5) * Sphere(2.95)
    return {
        "body": shell, "lid": lid, "spine": spine, "pole_hook": pole_hook, "bag_hook": bag_hook,
        "bag_link": bag_link, "load_cell": load_cell(),
        "pcb": fillet(box(-36, 52, 8.4, 27, 118, 10).edges().filter_by(Axis.Z), 2) - _holes(PCB_BOLTS, 1.3),
        "esp32": fillet(box(-7.9, 91, 10.8, 7.9, 108.6, 13.2).edges().filter_by(Axis.Z), 0.6),
        "hx711": box(-30, 60, 10, -14, 72, 11.8), "battery": battery,
        "oled": oled, "screen": box(-14, 82, D - T, 14, 100, D - T + 0.6),
        "buzzer": Pos(28, 126, 28.6) * (Cylinder(6, 9.4) - Pos(0, 0, 4.7) * Cylinder(1.2, 2)),
        "led_ok": dome(-14), "led_alarm": dome(0),
    }


def _holes(points, r):
    cut = Pos(*points[0], 9) * Cylinder(r, 20)
    for x, y in points[1:]:
        cut += Pos(x, y, 9) * Cylinder(r, 20)
    return cut


def screw(x, y, z, r, length, axis="z", head=None, tall=1.4):
    """A socket-head screw. `z` is the seat under the head; the shank runs away from it."""
    head = head or r * 1.85
    s = Pos(0, 0, -length / 2) * Cylinder(r, length) + fillet((Pos(0, 0, tall / 2) * Cylinder(head, tall)).edges(), 0.25)
    s -= Pos(0, 0, tall) * extrude(RegularPolygon(head * 0.5, 6), amount=-tall * 0.7)
    return Pos(x, y, z) * (Rot(-90, 0, 0) if axis == "y" else Rot(0, 0, 0)) * s


def details():
    """Everything that makes it look and fit like a real product. name -> (shape, main part it moves with)."""
    d = {}
    hy = CELL["height"] / 2
    # Outside
    d["lens"] = (fillet(box(-17.9, 78.6, D - 1.15, 17.9, 103.4, D - 0.1).edges().filter_by(Axis.Z), 2.4), "lid")
    d["button"] = (fillet((Pos(*BUTTON, D - 0.6) * Cylinder(5.1, 4)).edges().sort_by(Axis.Z)[-1], 0.8), "lid")
    for i, (x, y) in enumerate(LID_BOLTS):
        d[f"lid_screw_{i + 1}"] = (screw(x, y, D - 1.4, 1.2, 8, head=2.7, tall=1.3), "lid")
    collar = axle(0, H + 0.7, MID, 8.5, 1.4) - axle(0, H + 0.7, MID, 5.05, 3)
    d["hook_collar"] = (collar, "pole_hook")
    nut = extrude(RegularPolygon(8, 6), amount=5) - Pos(0, 0, 2.5) * Cylinder(5, 6)
    d["hook_nut"] = (Pos(0, H - T - 10, MID) * Rot(90, 0, 0) * nut, "pole_hook")
    d["hook_thread"] = (axle(0, 125.4, MID, 5, 12.4), "pole_hook")
    # Load path fasteners and strain gauges
    for i, x in enumerate(CELL_BOLTS):
        d[f"cell_bolt_{i + 1}"] = (screw(x, CELL_Y + hy + SHELF, MID, 2, 15, "y", 3.2, 3.2), "load_cell")
    d["link_bolt"] = (screw(LINK_BOLT, CELL_Y + hy, MID, 2.1, 22, "y", 4.2, 3.6), "load_cell")
    for name, y in (("top", CELL_Y + hy + 0.6), ("bottom", CELL_Y - hy - 0.6)):
        pot = box(CELL_X - 13, y - 0.6, MID - 5, CELL_X + 13, y + 0.6, MID + 5)
        d[f"gauge_{name}"] = (fillet(pot.edges().filter_by(Axis.Y), 2), "load_cell")
    # Main board
    for i, (x, y) in enumerate(PCB_BOLTS):
        d[f"pcb_screw_{i + 1}"] = (screw(x, y, 10, 0.95, 5, head=2.2), "pcb")
    d["module_board"] = (box(-9, 90, 10, 9, 115.5, 10.8), "esp32")
    ant = box(-7.5, 114, 10.8, 7.5, 114.6, 10.85)
    for i in range(5):
        x = -7.5 + 3 * i
        ant += box(x, 110, 10.8, x + 0.6, 114.6, 10.85) + box(x + 0.6, 110, 10.8, x + 1.5, 110.6, 10.85)
    d["antenna"] = (ant, "esp32")
    pads = None
    for i in range(14):
        for x in (-9.7, 9.0):
            q = box(x, 91.2 + 1.27 * i, 10, x + 0.7, 92 + 1.27 * i, 10.5)
            pads = q if pads is None else pads + q
    d["module_pads"] = (pads, "esp32")
    d["adc_chip"] = (box(-27, 63.5, 11.8, -17, 68.5, 13.4), "hx711")
    d["adc_pins"] = (_legs(-26.4, 8, 1.27, 62.5, 69.5, 11.8), "hx711")
    d["regulator"] = (box(-29, 80, 10, -22.5, 83.5, 11.7), "pcb")
    d["regulator_pins"] = (_legs(-28.3, 3, 2.3, 78.2, 84.4, 10), "pcb")
    d["transistor"] = (box(15, 104, 10, 18, 105.6, 11.1), "pcb")
    d["diode"] = (box(14.4, 99, 10, 18.6, 101.6, 12.2), "pcb")
    d["inductor"] = (fillet(box(-31, 88, 10, -23, 96, 13.2).edges().filter_by(Axis.Z), 1.6), "pcb")
    for i, (x, y) in enumerate([(-19, 81), (-19, 86), (-18, 92)]):
        d[f"capacitor_{i + 1}"] = (axle(x, y, 12.4, 2, 4.8, "z"), "pcb")
    chips = [(-9, 84), (-5, 84), (-1, 84), (3, 84), (7, 84), (13, 88), (13, 92), (17, 88), (17, 92), (-8, 62), (-8, 66), (-8, 70),
             (-20, 100), (-20, 104), (-24, 100), (-24, 104), (-28, 100), (-28, 104), (20, 82), (14, 82)]
    for i, (x, y) in enumerate(chips):
        d[f"smd_{i + 1:02d}"] = (box(x - 1, y - 0.6, 10, x + 1, y + 0.6, 10.65), "pcb")
    for name, x, y, n in (("cell_plug", -1, 55, 4), ("oled_plug", -2, 75, 4), ("power_plug", 15, 71, 2), ("buzzer_plug", 14, 110, 2)):
        wide = 2.4 + 2 * n
        plug = box(x, y, 10, x + wide, y + 5.5, 15.5) - box(x + 0.8, y + 0.8, 11.2, x + wide - 0.8, y + 4.7, 16)
        d[name] = (plug, "pcb")
    # Charging board with a downward USB-C socket
    d["charger"] = (box(USB_X - 9, 3, 12, USB_X + 9, 20, 13.6), "charger")
    usb = fillet(box(USB_X - 4.5, 0.6, 13.6, USB_X + 4.5, 8, 16.8).edges().filter_by(Axis.Y), 1.5)
    d["usb_c"] = (usb - fillet(box(USB_X - 3.9, 0, 14.1, USB_X + 3.9, 7, 16.3).edges().filter_by(Axis.Y), 1.0), "charger")
    d["usb_tongue"] = (box(USB_X - 3.1, 1.4, 14.9, USB_X + 3.1, 6.9, 15.5), "charger")
    d["charge_chip"] = (box(USB_X - 2.5, 11, 13.6, USB_X + 2.5, 15, 15.1), "charger")
    # Cell ends: positive cap, insulator and tabs
    d["cell_cap"] = (axle(38, 110.01, 14, 3.4, 1.0), "battery")
    d["cell_ring"] = (axle(38, 109.66, 14, 8, 0.3) - axle(38, 109.66, 14, 4, 1), "battery")
    d["cell_tab_top"] = (box(35.5, 110.55, 13, 40.5, 110.75, 23.6), "battery")
    d["cell_tab_bottom"] = (box(35.5, 44.2, 13, 40.5, 44.4, 23.6), "battery")
    return d


def _legs(x0, count, pitch, y0, y1, z):
    legs = None
    for i in range(count):
        x = x0 + i * pitch
        leg = box(x, y0, z, x + 0.5, y1, z + 0.25)
        legs = leg if legs is None else legs + leg
    return legs


def _bent(big, small, start, size):
    with BuildLine() as path:
        CenterArc((0, 0, 0), big, start, size)
    line = path.wires()[0]
    return sweep(Plane(origin=line @ 0, z_dir=line % 0) * Circle(small), path=line)


COLORS = {"body": (0.85, 0.87, 0.9), "lid": (0.2, 0.45, 0.75), "spine": (0.55, 0.57, 0.6), "pcb": (0.05, 0.4, 0.2),
          "battery": (0.1, 0.25, 0.6), "screen": (0.05, 0.1, 0.15), "led_ok": (0.1, 0.8, 0.2),
          "led_alarm": (0.9, 0.1, 0.1), "load_cell": (0.75, 0.76, 0.78)}
PRINTED = ("body", "lid")


def drawing(assembly, out):
    """Front and side views with hidden lines, as DXF and SVG."""
    views = []
    for origin, up, shift in (((0, 70, 900), (0, 1, 0), 0), ((900, 70, 18), (0, 1, 0), 160)):
        visible, hidden = assembly.drawing_view(origin, up, look_at=(0, 70, 18))
        views.append((Compound(visible).moved(Pos(shift, 0)), Compound(hidden).moved(Pos(shift, 0))))
    for exporter, suffix in ((ExportDXF(), "dxf"), (ExportSVG(scale=2), "svg")):
        exporter.add_layer("visible")
        exporter.add_layer("hidden", line_type=LineType.ISO_DASH)
        for visible, hidden in views:
            exporter.add_shape(visible, layer="visible")
            exporter.add_shape(hidden, layer="hidden")
        exporter.write(out / f"general_arrangement.{suffix}")


def main():
    here = pathlib.Path(__file__).resolve().parent
    out = here / "out"
    (out / "parts").mkdir(parents=True, exist_ok=True)
    (here / "print").mkdir(exist_ok=True)
    parts = build()
    extra = details()
    detail_dir = out / "detail"
    shutil.rmtree(detail_dir, ignore_errors=True)
    detail_dir.mkdir()
    listing = []
    for name, shape in [*parts.items(), *((k, v[0]) for k, v in extra.items())]:
        main_part = name in parts
        shape.label = name
        shape.color = Color(*COLORS.get(name, (0.3, 0.3, 0.32)))
        export_stl(shape, (out / "parts" if main_part else detail_dir) / f"{name}.stl", tolerance=0.02 if main_part else 0.01,
                   angular_tolerance=0.12)
        if main_part:
            export_step(shape, out / "parts" / f"{name}.step")
        size = shape.bounding_box().size
        listing.append({"name": name, "size_mm": [round(size.X, 1), round(size.Y, 1), round(size.Z, 1)],
                        "volume_mm3": round(shape.volume, 1)})
    (detail_dir / "moves_with.json").write_text(json.dumps({k: v[1] for k, v in extra.items()}, indent=1) + "\n")
    for name in PRINTED:
        export_stl(parts[name], here / "print" / f"{name}.stl", tolerance=0.05)
    assembly = Compound(label="drip_sense", children=[*parts.values(), *(v[0] for v in extra.values())])
    export_step(assembly, here / "assembly.step")
    export_stl(assembly, here / "assembly.stl", tolerance=0.2, angular_tolerance=0.5)
    drawing(assembly, here)
    (here / "parts.json").write_text(json.dumps(listing, indent=2) + "\n")
    solid = {**parts, **{k: v[0] for k, v in extra.items()}}
    found = clashes(solid)
    print(f"{len(solid)} parts; clashes: {found or 'none'}")
    if found:
        raise SystemExit(1)


# Pairs that are meant to share space: threads, welds, solder and plugged-in ends.
JOINED = {("spine", "pole_hook"), ("bag_hook", "bag_link"), ("spine", "hook_thread"), ("pole_hook", "hook_thread"), ("hook_nut", "hook_thread"),
          ("adc_chip", "adc_pins"), ("regulator", "regulator_pins")}
THREADED = {"lid_screw": "body", "pcb_screw": "body", "cell_bolt": "load_cell", "link_bolt": "bag_link"}


def clashes(solid):
    """Every pair of parts, so nothing can pass through anything else unnoticed."""
    bad = []
    boxes = {k: v.bounding_box() for k, v in solid.items()}
    for a, b in itertools.combinations(solid, 2):
        if (a, b) in JOINED or (b, a) in JOINED:
            continue
        if any((x.startswith(k) and y == v) for x, y in ((a, b), (b, a)) for k, v in THREADED.items()):
            continue
        p, q = boxes[a], boxes[b]
        if any(getattr(p.min, i) >= getattr(q.max, i) or getattr(q.min, i) >= getattr(p.max, i) for i in "XYZ"):
            continue
        hit = solid[a] & solid[b]
        volume = sum(s.volume for s in hit.solids()) if hit else 0
        if volume > 0.5:
            bad.append(f"{a}/{b} {volume:.1f} mm3")
    return bad


if __name__ == "__main__":
    main()
