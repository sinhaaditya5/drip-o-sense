#!/usr/bin/env python3
"""Captioned demo video from the renders, turntable frames, screenshots and charts. Silent."""
import pathlib
import shutil
import subprocess

from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parents[1]
ASSETS, FRAMES, WORK = ROOT / "docs/assets", ROOT / "build/frames", ROOT / "build/video"
W, H, FPS = 1280, 720, 18
FONT_CANDIDATES = (
    "/System/Library/Fonts/Helvetica.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "C:/Windows/Fonts/segoeui.ttf",
)
FONT = next((p for p in FONT_CANDIDATES if pathlib.Path(p).exists()), None)


def _font(size):
    return ImageFont.truetype(FONT, size) if FONT else ImageFont.load_default(size)


def card(image, caption):
    canvas = Image.new("RGB", (W, H), "#080c13")
    pic = Image.open(image).convert("RGB")
    pic.thumbnail((W - 80, H - 140))
    canvas.paste(pic, ((W - pic.width) // 2, 20 + (H - 140 - pic.height) // 2))
    draw = ImageDraw.Draw(canvas)
    font, small = _font(34), _font(18)
    draw.text((W / 2, H - 80), caption, font=font, fill="#ffffff", anchor="mm")
    draw.text((W / 2, H - 30), "Concept and simulation. Not a medical device.", font=small, fill="#a9bdd4", anchor="mm")
    return canvas


def main():
    shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir(parents=True)
    n = 0

    def emit(img):
        nonlocal n
        img.save(WORK / f"{n:05d}.png", compress_level=1)
        n += 1

    def hold(image, caption, seconds=5):
        frame = card(ASSETS / image, caption)
        for _ in range(int(seconds * FPS)):
            emit(frame)

    hold("renders/in_use.jpg", "Drip-Sense: know before the IV bag runs out")
    turntable = sorted(FRAMES.glob("*.png"))
    if not turntable:
        raise FileNotFoundError(f"No turntable frames found in {FRAMES}; run `make renders` first")
    for f in turntable:
        emit(card(f, "A load cell weighs the bag; the device alarms by itself"))
    hold("app/ward.jpg", "The ward screen lists beds by urgency (made-up beds)", 6)
    hold("charts/fig_run.png", "Tested in simulation with the real alarm code", 6)
    hold("renders/exploded_annotated.jpg", "Next: build it, measure it, talk to nurses")
    out = ROOT / "deliverables/drip_sense_demo.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", str(WORK / "%05d.png"), "-c:v",
                    "libx264", "-pix_fmt", "yuv420p", "-crf", "24", str(out)], check=True)
    shutil.rmtree(WORK)
    print(f"{out.name}: {n / FPS:.0f} s")


if __name__ == "__main__":
    main()
