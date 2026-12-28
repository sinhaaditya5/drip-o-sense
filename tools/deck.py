#!/usr/bin/env python3
"""Investor deck. Numbers come from results/ and docs/BUSINESS_MODEL.md; team and ask are left for the founder."""
import json
import pathlib

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

ROOT = pathlib.Path(__file__).resolve().parents[1]
ASSETS = ROOT / "docs/assets"
ward = json.loads((ROOT / "results/ward.json").read_text(encoding="utf-8"))
acc = json.loads((ROOT / "results/accuracy.json").read_text(encoding="utf-8"))
INK, SOFT = RGBColor(0x16, 0x21, 0x2B), RGBColor(0x52, 0x61, 0x6D)

deck = Presentation()
deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)


def text(slide, x, y, w, h, lines, size, colour=INK, bold=False):
    frame = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)).text_frame
    frame.word_wrap = True
    for i, line in enumerate(lines):
        para = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        para.text, para.space_after = line, Pt(12)
        para.font.size, para.font.bold, para.font.color.rgb = Pt(size), bold, colour


def slide(title, lines, image=None, note=""):
    s = deck.slides.add_slide(deck.slide_layouts[6])
    text(s, 0.7, 0.5, 12, 1, [title], 34, bold=True)
    text(s, 0.7, 1.8, 5.6 if image else 11.8, 4.8, lines, 20)
    if image:
        pic = s.shapes.add_picture(str(ASSETS / image), Inches(6.8), Inches(1.8), width=Inches(5.9))
        limit = Inches(5.0)
        if pic.height > limit:
            pic.width, pic.height = int(pic.width * limit / pic.height), limit
    text(s, 0.7, 6.8, 12, 0.5, ["Unvalidated prototype. Not a medical device." + (" " + note if note else "")], 12, SOFT)


slide("Drip-Sense", ["A clip-on monitor that tells the ward when an IV bag is about to run out."], "renders/in_use.jpg",
      "Render, not a photo.")
slide("Problem", ["Gravity drips are checked by eye.", "A bag can run dry or stop without anyone noticing.",
                  "How often this happens, and what hospitals would pay, is not yet measured. That is our first task."])
slide("Solution", ["The bag hangs from a load cell.", "The device shows volume, rate and time left, and alarms by itself.",
                   "A ward screen lists beds by urgency and works without internet."], "renders/exploded_annotated.jpg")
slide("Ward screen", ["Working software with a 3D ward view.", "Shown here with made-up beds."], "app/ward.jpg")
slide("Evidence so far (simulation only)", [
    f"Firmware alarm code, {ward['beds']} simulated beds, {ward['hours']} hours.",
    f"Empty-bag alarms missed: {ward['missed_empty']} of {ward['empty_alarms'] + ward['missed_empty']}.",
    f"Blocked lines detected: {ward['blocks_detected']}, median delay {ward['block_delay_s_median']} s.",
    f"Nearly-empty bench model: {acc['empty_alarm']['missed']} missed in {acc['empty_alarm']['runs']} runs.",
    "No hardware has been built or tested."], "charts/fig_run.png", "Simulated.")
slide("Market", ["India: about 1.4 to 1.9 million hospital beds, about 60 % private.",
                 "If 1 to 3 % of private beds used this: about 8,000 to 34,000 devices.", "The adoption rate is a guess."])
slide("Competition", ["Dripo (drop counter): ₹11,000 to ₹20,000 listed.", "Accuflow: ₹25,000 listed.",
                      "DipDop: ₹15,000 plus tax listed.", "Our hypothesis: much cheaper, any drip set, offline ward view."],
      note="Listed prices are old or seller-quoted.")
slide("Business model (assumptions)", ["Device ₹7,500.", "Yearly dashboard, calibration and replacement ₹1,200 per bed.",
                                       "Parts and assembly ₹2,500 to ₹3,500 at about 100 units."])
slide("Regulation and roadmap", ["Likely CDSCO Class C. To be confirmed.", "1. Prove it, 4 to 6 weeks.",
                                 "2. Ward prototype, 8 to 10 weeks.", "3. Supervised pilot, 3 to 6 months.",
                                 "4. Licensing and sales, 12 months or more."])
slide("What we are asking for", ["Mentoring, lab access and an introduction to a pilot hospital.",
                                 "Prototype costs: phase 1 ₹15,000 to ₹25,000; phase 2 ₹40,000 to ₹75,000.",
                                 "Pilot: ₹1 to 3 lakh.", "Team: [add your name, background and advisers]"])
(ROOT / "deliverables").mkdir(exist_ok=True)
deck.save(ROOT / "deliverables/drip_sense_deck.pptx")
print("deck written")
