"""Run the firmware logic against the plant model and score it against the targets in docs/MVP_SCOPE.md."""
import json

import numpy as np

from core import BITS, Monitor, ROOT
from plant import HZ, trace
from plotstyle import AQUA, BLUE, INK, ORANGE, RED, SOFT, plt, title

CHARTS = ROOT / "docs/assets/charts"


def run(tr, expected, profile=0):
    t, load, vol, rate = tr
    m = Monitor(profile, expected)
    rows = []
    for i in range(t.size):
        m.sample(load[i], t[i])
        if i % HZ == HZ - 1:
            m.tick(t[i])
            r = m.read()
            rows.append((t[i], vol[i], rate[i], r["volume_ml"], r["rate_ml_h"], r["rate_valid"], r["alarms"],
                         r["minutes_left"]))
    return np.array(rows)


def first(rows, bit, after=0.0):
    hit = rows[(rows[:, 0] >= after) & ((rows[:, 6].astype(int) & bit) > 0)]
    return float(hit[0, 0]) if len(hit) else None


def accuracy():
    rates, out = [10, 20, 50, 100, 150, 250], []
    for rate in rates:
        vol_err, rate_err = [], []
        for seed in range(5):
            rows = run(trace(1800, ml_h=rate, seed=seed, temp_c_per_h=1.0), rate)
            late = rows[rows[:, 0] > 600]
            vol_err.append(np.max(np.abs(late[:, 3] - late[:, 1])))
            ok = late[late[:, 5] > 0]
            rate_err.append(np.percentile(np.abs(ok[:, 4] - ok[:, 2]) / ok[:, 2] * 100, 95) if len(ok) else np.nan)
        valid_rates = [v for v in rate_err if np.isfinite(v)]
        out.append({"rate_ml_h": rate, "volume_err_ml_max": round(float(np.max(vol_err)), 2),
                    "rate_err_pct_p95": round(float(max(valid_rates)), 1) if valid_rates else None})
    return out


def empty_alarm(runs=100):
    rng = np.random.default_rng(1)
    missed, margins, raises = 0, [], 0
    for seed in range(runs):
        rate = float(rng.uniform(20, 250))
        ml0 = 50 + rate * 0.25
        rows = run(trace(int((ml0 / rate) * 3600 * 1.3), ml0=ml0, ml_h=rate, seed=seed, sway_g=rng.uniform(0, 2),
                         knocks_per_h=2), rate)
        on = (rows[:, 6].astype(int) & BITS["nearly_empty"]) > 0
        raises = max(raises, int(on[0]) + int(np.count_nonzero(on[1:] & ~on[:-1])))
        at = first(rows, BITS["nearly_empty"])
        if at is None:
            missed += 1
        else:
            margins.append(float(rows[rows[:, 0] == at][0, 1]))
    return {"runs": runs, "missed": missed, "max_raises_per_bag": raises,
            "true_ml_at_alarm_min": round(min(margins), 1) if margins else None,
            "true_ml_at_alarm_max": round(max(margins), 1) if margins else None}


def blocked():
    out = []
    for rate in (20, 50, 100, 250):
        delays = []
        for seed in range(10):
            rows = run(trace(2400, ml_h=rate, seed=seed, block_at=900), rate)
            at = first(rows, BITS["no_flow"], after=900)
            delays.append(None if at is None else at - 900)
        hit = [d for d in delays if d is not None]
        out.append({"rate_ml_h": rate, "missed": len(delays) - len(hit),
                    "delay_s_median": float(np.median(hit)) if hit else None,
                    "delay_s_max": float(max(hit)) if hit else None})
    return out


def false_alarms(hours=240):
    """Healthy drips with knocks, sway and temperature change. Any no-flow, fast or empty onset is false."""
    watched = BITS["no_flow"] | BITS["fast_flow"] | BITS["nearly_empty"] | BITS["sensor_fault"]
    counts = {k: 0 for k in ("no_flow", "fast_flow", "nearly_empty", "sensor_fault")}
    rng = np.random.default_rng(2)
    for seed in range(hours // 2):
        rate = float(rng.choice([20, 40, 80, 125]))
        rows = run(trace(7200, ml_h=rate, seed=1000 + seed, knocks_per_h=2, sway_g=rng.uniform(0, 1.5),
                         temp_c_per_h=rng.uniform(-1.5, 1.5)), rate)
        flags = rows[:, 6].astype(int) & watched
        rising = flags[1:] & ~flags[:-1]
        for name in counts:
            counts[name] += int(np.count_nonzero(rising & BITS[name]))
    total = sum(counts.values())
    return {"bed_hours": hours, "onsets": counts, "per_bed_per_day": round(total / hours * 24, 2)}


def drift_scan():
    out = []
    for drift in (0, 1, 2, 4):
        errs = []
        for seed in range(5):
            rows = run(trace(2400, ml_h=20, seed=seed, temp_c_per_h=drift), 20)
            ok = rows[(rows[:, 0] > 900) & (rows[:, 5] > 0)]
            if len(ok):
                errs.append(np.percentile(np.abs(ok[:, 4] - ok[:, 2]) / ok[:, 2] * 100, 95))
        out.append({"temp_c_per_h": drift, "rate_err_pct_p95_at_20": round(float(max(errs)), 1) if errs else None})
    return out


def chart():
    rows = run(trace(int(3600 * 2.2), ml0=240, ml_h=120, seed=3, knocks_per_h=2, block_at=None), 120)
    h = rows[:, 0] / 60
    fig, ax = plt.subplots(3, 1, figsize=(10, 7), sharex=True, height_ratios=(3, 2, 1.3))
    ax[0].plot(h, rows[:, 1], color="#9fc6f3", lw=6, label="true volume"), ax[0].plot(h, rows[:, 3], color=BLUE, lw=1.4, label="device reading")
    ax[0].set_ylabel("volume (mL)"), ax[0].legend(loc="lower left"), ax[0].set_ylim(0, 260)
    valid = np.where(rows[:, 5] > 0, rows[:, 4], np.nan)
    ax[1].plot(h, rows[:, 2], color="#9fc6f3", lw=6, label="true rate"), ax[1].plot(h, valid, color=BLUE, lw=1.4, label="device reading")
    ax[1].set_ylabel("rate (mL/h)"), ax[1].set_ylim(0, 160), ax[1].legend(loc="lower left")
    flags = (("disturbed", "Knock ignored", AQUA), ("nearly_empty", "Nearly empty", ORANGE), ("critical_empty", "Critical", RED))
    for i, (name, label, colour) in enumerate(flags):
        on = (rows[:, 6].astype(int) & BITS[name]) > 0
        ax[2].fill_between(h, i - 0.32, i + 0.32, where=on, color=colour, lw=1.5, edgecolor=colour)
        if name != "disturbed":
            start = h[np.argmax(on)]
            for a in ax[:2]:
                a.axvline(start, color=colour, lw=1, ls=(0, (4, 3)))
            ax[0].annotate(f"{rows[np.argmax(on), 1]:.0f} mL left", (start, 200), xytext=(-6, 0), textcoords="offset points", ha="right", size=10, color=INK)
    ax[2].set_yticks(range(3), [f[1] for f in flags]), ax[2].set_ylim(2.6, -0.6), ax[2].grid(axis="y", visible=False)
    ax[2].tick_params(axis="y", labelcolor=INK), ax[2].set_xlabel("minutes")
    title(fig, "One bag from 240 mL to empty", "120 mL/h with random knocks, using the firmware's own alarm code.")
    fig.savefig(CHARTS / "fig_run.png")
    plt.close(fig)


if __name__ == "__main__":
    CHARTS.mkdir(parents=True, exist_ok=True)
    res = {"simulated": True, "accuracy": accuracy(), "empty_alarm": empty_alarm(), "blocked_line": blocked(),
           "false_alarms": false_alarms(), "drift_scan": drift_scan()}
    out_path = ROOT / "results/accuracy.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    fig, ax = plt.subplots(figsize=(8, 4))
    x, y = [a["rate_ml_h"] for a in res["accuracy"]], [a["rate_err_pct_p95"] for a in res["accuracy"]]
    ax.plot(x, y, "o-", color=BLUE, ms=8, mec="white", mew=1.5)
    for u, v in zip(x, y):
        ax.annotate(f"{v} %", (u, v), xytext=(7, 7), textcoords="offset points", weight="bold", size=10)
    ax.hlines(10, 50, 260, color=RED, lw=1.5)
    ax.annotate("target limit, 50 mL/h and above", (260, 10), xytext=(0, 6), textcoords="offset points", ha="right", color=SOFT, size=10)
    ax.set_xlabel("flow rate (mL/h)"), ax.set_ylabel("rate error (%)"), ax.set_ylim(0, 11.8), ax.set_xlim(0, 265)
    title(fig, "Flow rate is measured best on faster drips", "95th percentile error after 10 minutes, worst of 5 runs.")
    fig.savefig(CHARTS / "fig_rate_error.png")
    plt.close(fig)
    chart()
    print(json.dumps(res))
