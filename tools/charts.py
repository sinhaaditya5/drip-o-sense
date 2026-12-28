#!/usr/bin/env python3
"""Charts drawn from results/*.json, so they cannot drift from the runs. (sim/accuracy.py draws its own two.)"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sim"))
from plotstyle import BLUE, GREY, INK, RED, SOFT, plt, title  # noqa: E402

CHARTS = ROOT / "docs/assets/charts"
R = {p.stem: json.loads(p.read_text()) for p in (ROOT / "results").glob("*.json")}


def bars(ax, names, values, labels, colours):
    ax.barh(names, values, height=0.5, color=colours)
    for i, (v, text) in enumerate(zip(values, labels)):
        ax.annotate(text, (v, i), xytext=(6, 0), textcoords="offset points", va="center", color=INK, weight="bold")
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", labelcolor=INK)


def blocked():
    rows = R["accuracy"]["blocked_line"]
    fig, ax = plt.subplots(figsize=(8, 4))
    bars(ax, [f"{r['rate_ml_h']} mL/h" for r in rows], [r["delay_s_median"] / 60 for r in rows],
         [f"{r['delay_s_median'] / 60:.1f} min" for r in rows], BLUE)
    ax.set_xlabel("minutes from blockage to alarm (median of 10 runs)")
    ax.set_xlim(0, 7)
    title(fig, "Slow drips take longest to flag when blocked", "Every blocked line was flagged; none were missed.")
    fig.savefig(CHARTS / "fig_blocked_line.png")


def structure():
    parts = {"bag_hook": "Bag hook", "load_cell": "Load cell", "spine": "Spine"}
    rows = [R["structure"][k] for k in parts]
    fig, ax = plt.subplots(figsize=(8, 3.6))
    bars(ax, [f"{n}\n{r['material']}" for n, r in zip(parts.values(), rows)], [r["safety_factor_p99"] for r in rows],
         [str(r["safety_factor_p99"]) for r in rows], BLUE)
    ax.axvline(1, color=RED, lw=1.5)
    ax.annotate("yield", (1, -0.42), xytext=(4, 0), textcoords="offset points", color=SOFT, va="center", size=9.5)
    ax.set_xlabel("safety factor: yield stress / 99th percentile stress")
    ax.set_xlim(0, max(r["safety_factor_p99"] for r in rows) * 1.15)
    title(fig, "The spine is the weakest link in the load path", f"{rows[0]['load_N']:.0f} N (5 kg) hanging load, linear static, simplified supports.")
    fig.savefig(CHARTS / "fig_structure.png")


def rail():
    rail_v = R["circuit"]["rail_min_V"]
    names = {"LDO from full cell 4.2 V": "Full cell, 4.2 V", "LDO from nominal cell 3.7 V": "Nominal cell, 3.7 V",
             "LDO from low cell 3.45 V": "Low cell, 3.45 V", "LDO from empty cell 3.2 V": "Empty cell, 3.2 V"}
    values = [rail_v[k] for k in names]
    ok = [R["circuit"]["rail_ok"][k] for k in names]
    fig, ax = plt.subplots(figsize=(8, 3.9))
    ax.axvline(3.0, color=RED, lw=1.5, zorder=1)
    ax.hlines(range(len(values)), 3.0, values, color=GREY, lw=2)
    ax.scatter(values, range(len(values)), s=90, color=[BLUE if o else RED for o in ok], zorder=3)
    for i, (v, o) in enumerate(zip(values, ok)):
        ax.annotate(f"{v:.2f} V" + ("" if o else "  below limit"), (v, i), xytext=(0, 11), textcoords="offset points", ha="center", weight="bold")
    ax.annotate("3.0 V limit", (3.0, 3.42), xytext=(5, 0), textcoords="offset points", color=SOFT, size=9.5)
    ax.set_yticks(range(len(names)), names.values())
    ax.tick_params(axis="y", labelcolor=INK)
    ax.set_ylim(3.6, -0.6)
    ax.set_xlim(2.8, 3.4)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("lowest 3.3 V rail voltage during a 500 mA Wi-Fi burst")
    title(fig, "An almost flat cell cannot hold up the 3.3 V rail", "ngspice. The low-battery alarm fires first, at about 3.4 V.")
    fig.savefig(CHARTS / "fig_rail.png")


if __name__ == "__main__":
    CHARTS.mkdir(parents=True, exist_ok=True)
    blocked(), structure(), rail()
    print("charts written")
