"""General-arrangement sheet: front, side and lid-off views at 1:1 on A3, with the main dimensions. PDF and PNG."""
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from build123d import Compound  # noqa: E402

from model import CASE, ROOT, build, details  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
INK, SOFT = "#111820", "#47627d"
LID_SIDE = ("lid", "oled", "screen", "buzzer", "led_ok", "led_alarm")
plt.rcParams.update({"font.family": ["Arial", "Helvetica", "DejaVu Sans"], "pdf.fonttype": 42})


def lines(shapes, origin):
    seen, _ = Compound(children=list(shapes)).drawing_view(origin, (0, 1, 0), look_at=(0, 70, 18))
    for edge in seen:
        n = 2 if edge.geom_type.name == "LINE" else 24
        pts = [edge @ (i / (n - 1)) for i in range(n)]
        yield [p.X for p in pts], [p.Y for p in pts]


def main():
    parts, extra = build(), details()
    everything = [*parts.values(), *(v[0] for v in extra.values())]
    inner = [v for k, v in parts.items() if k not in LID_SIDE] + [s for s, follows in extra.values() if follows not in LID_SIDE]
    fig = plt.figure(figsize=(420 / 25.4, 297 / 25.4))
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, 420), ax.set_ylim(0, 297), ax.axis("off")
    ax.add_patch(plt.Rectangle((10, 10), 400, 277, fill=False, lw=1.4, ec=INK))

    def view(shapes, origin, x, y, name):
        for u, v in lines(shapes, origin):
            ax.plot([a + x for a in u], [b + y for b in v], color=INK, lw=0.55, solid_capstyle="round")
        ax.text(x, 51.5, name, ha="center", size=11, weight="bold", color=INK)

    def dim(a, b, at, text, vertical=False):
        """a, b: ends along the measured axis; at: where the dimension line sits."""
        p, q = ((at, a), (at, b)) if vertical else ((a, at), (b, at))
        ax.annotate("", p, q, arrowprops={"arrowstyle": "<|-|>", "lw": 0.7, "color": SOFT, "mutation_scale": 9, "shrinkA": 0, "shrinkB": 0})
        ax.text((p[0] + q[0]) / 2 - (2.5 if vertical else 0), (p[1] + q[1]) / 2 + (0 if vertical else 2.2), text, size=9.5, color=SOFT,
                ha="center", va="center" if vertical else "top", rotation=90 if vertical else 0)

    def ext(x0, y0, x1, y1):
        ax.plot([x0, x1], [y0, y1], color=SOFT, lw=0.4)

    # The projection is centred on the look-at point, (0, 70, 18).
    y, w, h, d = 168, CASE["width"], CASE["height"], CASE["depth"]
    fx, sx, ix = 92, 205, 320
    view(everything, (0, 70, 900), fx, y, "FRONT")
    view(everything, (900, 70, 18), sx, y, "RIGHT SIDE")
    view(inner, (0, 70, 900), ix, y, "FRONT, LID REMOVED")
    low, high = y - h / 2, y + h / 2
    for edge in (fx - w / 2, fx + w / 2):
        ext(edge, low - 2, edge, 61)
    dim(fx - w / 2, fx + w / 2, 62.5, f"{w}")
    for level in (low, high):
        ext(fx - w / 2 - 2, level, fx - w / 2 - 14, level)
    dim(low, high, fx - w / 2 - 12, f"{h}", True)
    top, bottom = y + 172 - 70, y - 32.5 - 70
    for level in (top, bottom):
        ext(fx - 4, level, fx - w / 2 - 25, level)
    dim(bottom, top, fx - w / 2 - 23, "204.5 over hooks", True)
    for edge in (sx - d / 2, sx + d / 2):
        ext(edge, low - 2, edge, 61)
    dim(sx - d / 2, sx + d / 2, 62.5, f"{d}")

    count = len(parts) + len(extra)
    ax.add_patch(plt.Rectangle((232, 10), 178, 38, fill=False, lw=1, ec=INK))
    ax.plot([232, 410], [30, 30], color=INK, lw=0.6)
    ax.text(236, 38.5, "DRIP-SENSE  General arrangement", size=14, weight="bold", va="center", color=INK)
    ax.text(236, 24.5, f"Scale 1:1 on A3   |   Dimensions in mm, nominal   |   {count} modelled parts", size=8.5, va="center", color=INK)
    ax.text(236, 16.5, "CONCEPT ONLY. Not built, not tested, not for patient use.", size=8.5, va="center", color="#b3261e", weight="bold")
    notes = ("Load path, all metal: pole hook, spine, load cell, bag link, bag hook.", "The printed case carries none of the bag's weight.",
             "The bag link must never touch the case: 1 mm clearance at the slot.", "Working load 1.2 kg, proof load 5 kg.")
    for i, note in enumerate(notes):
        ax.text(16, 41 - 7 * i, f"{i + 1}.  {note}", size=8.8, va="center", color=INK)
    fig.savefig(HERE / "general_arrangement.pdf")
    out = ROOT / "docs/assets/drawing"
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / "general_arrangement.png", dpi=130)
    print("sheet written,", count, "parts")


if __name__ == "__main__":
    main()
