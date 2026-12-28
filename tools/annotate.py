#!/usr/bin/env python3
"""Backdrop, titles and callouts for the Blender renders in build/product/. Writes docs/assets/ and the GIF frames.

Label positions come from callouts.json, which Blender computes from the CAD, so they stay on the right part.
"""
import json
import os
import pathlib
import shutil

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC, ASSETS = ROOT / "build/product", ROOT / "docs/assets"
ASSETS = pathlib.Path(os.environ["DS_ASSETS"]) if "DS_ASSETS" in os.environ else ASSETS
RENDERS, FRAMES = ASSETS / "renders", ROOT / "build/frames"
MARKS = json.loads((SRC / "callouts.json").read_text())
FONTS = {"bold": ("/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
         "plain": ("/System/Library/Fonts/Supplemental/Arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")}
CYAN, WHITE, SOFT = "#5fd4f5", "#ffffff", "#a9bdd4"
NOTE = "Concept design, not built or tested  \u00b7  rendered from the build123d CAD model in Blender (Cycles)"


def font(kind, size):
    return ImageFont.truetype(next(p for p in FONTS[kind] if pathlib.Path(p).exists()), round(size))


def backdrop(w, h, glow=(0.5, 0.45), radius=0.62):
    """Dark blue studio with a soft pool of light. Drawn small and enlarged, with noise against banding."""
    sw, sh = 240, max(1, round(240 * h / w))
    small = Image.new("RGB", (sw, sh))
    dark, light = (8, 12, 19), (50, 72, 94)
    reach = radius * max(sw, sh)
    for y in range(sh):
        for x in range(sw):
            d = min(1, (((x - glow[0] * sw) ** 2 + (y - glow[1] * sh) ** 2) ** 0.5) / reach)
            k = (1 - d * d) ** 2
            small.putpixel((x, y), tuple(round(a + (b - a) * k) for a, b in zip(dark, light)))
    big = small.resize((w, h), Image.BICUBIC).filter(ImageFilter.GaussianBlur(w / 200))
    noise = Image.effect_noise((w, h), 5).convert("RGB")
    return Image.blend(big, noise, 0.02).convert("RGBA")


def compose(name, **kw):
    pic = Image.open(SRC / f"{name}.png").convert("RGBA")
    base = backdrop(*pic.size, **kw)
    base.alpha_composite(pic)
    return base


def caption(img, title, subtitle, note=NOTE):
    d, k = ImageDraw.Draw(img), img.width / 1600
    d.text((48 * k, 34 * k), title, font=font("bold", 40 * k), fill=WHITE)
    d.text((48 * k, 86 * k), subtitle, font=font("plain", 20 * k), fill=SOFT, spacing=7 * k)
    d.text((48 * k, img.height - 40 * k), note, font=font("plain", 15 * k), fill=SOFT)


def pill(d, box, k):
    d.rounded_rectangle(box, 9 * k, fill=(12, 20, 35, 235), outline=CYAN, width=max(1, round(1.6 * k)))


def dot(d, x, y, k):
    d.ellipse((x - 5 * k, y - 5 * k, x + 5 * k, y + 5 * k), fill=CYAN, outline=WHITE, width=max(1, round(1.6 * k)))


def sides(img, marks, top, bottom):
    """Labels stacked down the left and right edges, in the order of their targets, so lines never cross."""
    d, k = ImageDraw.Draw(img), img.width / 1600
    f = font("bold", 19 * k)
    points = [(label, x * img.width, y * img.height) for label, x, y in marks]
    for left in (True, False):
        group = sorted((p for p in points if (p[1] < img.width / 2) == left), key=lambda p: p[2])
        gap = (bottom - top) * img.height / max(1, len(group))
        for i, (label, x, y) in enumerate(group):
            ly = top * img.height + gap * (i + 0.5)
            wide = d.textlength(label, font=f)
            x0 = 40 * k if left else img.width - 40 * k - wide - 24 * k
            edge = x0 + wide + 24 * k if left else x0
            d.line([(edge, ly), (edge + (26 * k if left else -26 * k), ly), (x, y)], fill=CYAN, width=max(1, round(1.6 * k)))
            dot(d, x, y, k)
            pill(d, (x0, ly - 19 * k, x0 + wide + 24 * k, ly + 19 * k), k)
            d.text((x0 + 12 * k, ly), label, font=f, fill=WHITE, anchor="lm")


def rows(img, marks, above, y_top, y_bottom):
    """Labels in a row above and a row below the parts, spread so they do not overlap."""
    d, k = ImageDraw.Draw(img), img.width / 1600
    f = font("bold", 16 * k)
    for names, y_row in ((above, y_top), ([m[0] for m in marks if m[0] not in above], y_bottom)):
        group = sorted(((label, x * img.width, y * img.height, d.textlength(label, font=f) + 20 * k) for label, x, y in marks if label in names),
                       key=lambda m: m[1])
        lefts, cursor = [], 40 * k
        for _, x, _, wide in group:
            lefts.append(max(cursor, x - wide / 2))
            cursor = lefts[-1] + wide + 12 * k
        limit = img.width - 40 * k
        for i in range(len(group) - 1, -1, -1):
            lefts[i] = min(lefts[i], limit - group[i][3])
            limit = lefts[i] - 12 * k
        ly = y_row * img.height
        for (label, x, y, wide), x0 in zip(group, lefts):
            edge = ly + 17 * k if y > ly else ly - 17 * k
            d.line([(x0 + wide / 2, edge), (x, y)], fill=CYAN, width=max(1, round(1.5 * k)))
            dot(d, x, y, k)
            pill(d, (x0, ly - 17 * k, x0 + wide, ly + 17 * k), k)
            d.text((x0 + 10 * k, ly), label, font=f, fill=WHITE, anchor="lm")


def save(img, name, quality=90):
    img.convert("RGB").save(RENDERS / name, quality=quality, **({"optimize": True} if name.endswith("jpg") else {}))
    print(name, img.size, (RENDERS / name).stat().st_size // 1024, "KB")


def main():
    RENDERS.mkdir(parents=True, exist_ok=True)
    for old in RENDERS.glob("*.png"):
        old.unlink()
    save(compose("hero"), "hero.jpg")
    save(compose("screen"), "screen.jpg")
    save(compose("board"), "board.jpg")
    save(compose("in_use", glow=(0.5, 0.55), radius=0.6), "in_use.jpg")
    img = compose("inside")
    save(img, "inside.jpg")
    caption(img, "Inside the monitor", "The bag hangs from metal all the way up.\nThe printed case carries none of its weight.")
    sides(img, MARKS["inside"], 0.16, 0.92)
    save(img, "inside_annotated.jpg")
    img = compose("exploded", radius=0.6)
    save(img, "exploded.jpg")
    caption(img, "Every part, in order", "Front cover on the left, case on the right, load path in between")
    rows(img, MARKS["exploded"], ("Lid screws", "Display lens", "Front cover", "Buzzer", "Main board", "Pole hook", "Steel spine", "Case"), 0.145, 0.915)
    save(img, "exploded_annotated.jpg")

    # Banner: the device and bag on the right, words on the left.
    img = compose("banner", glow=(0.76, 0.42), radius=0.5)
    d = ImageDraw.Draw(img)
    d.text((130, 300), "Drip-Sense", font=font("bold", 170), fill=WHITE)
    d.text((138, 510), "Know before the IV bag runs out", font=font("plain", 62), fill="#d5e4f3")
    d.text((138, 612), "Firmware, ward software, CAD and simulations from one set of parameters", font=font("plain", 34), fill=SOFT)
    d.text((138, 850), "Unvalidated prototype. Not a medical device.", font=font("plain", 30), fill=SOFT)
    img.convert("RGB").resize((1920, 800), Image.LANCZOS).save(ASSETS / "banner.jpg", quality=90, optimize=True)
    print("banner.jpg")

    source = sorted((SRC / "frames").glob("*.png"))
    if source:
        shutil.rmtree(FRAMES, ignore_errors=True)
        FRAMES.mkdir(parents=True)
        base = backdrop(960, 720)
        for i, path in enumerate(source):
            frame = base.copy()
            frame.alpha_composite(Image.open(path).convert("RGBA"))
            frame.convert("RGB").save(FRAMES / f"{i:04d}.png", compress_level=1)
        print(len(source), "frames")


if __name__ == "__main__":
    main()
