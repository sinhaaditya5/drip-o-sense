"""One look for every chart. Colours are a colour-blind-checked set, used in this order."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
INK, SOFT, GRID, RED, GREY = "#191919", "#666666", "#e8e8e8", "#c62828", "#b5bcc4"

plt.rcParams.update({
    "font.family": ["Arial", "Helvetica", "DejaVu Sans"], "font.size": 11, "text.color": INK, "axes.labelcolor": SOFT,
    "xtick.color": SOFT, "ytick.color": SOFT, "axes.edgecolor": "#c9ced4", "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "axes.axisbelow": True, "grid.color": GRID, "grid.linewidth": 0.8, "xtick.major.size": 0, "ytick.major.size": 0,
    "lines.linewidth": 2, "lines.solid_capstyle": "round", "legend.frameon": False, "figure.facecolor": "white", "savefig.dpi": 170,
})


def title(fig, main, sub):
    """Title and subtitle at the top left. Every chart says it is simulated."""
    h = fig.get_figheight()
    fig.text(0.02, 1 - 0.16 / h, main, size=15, weight="bold", va="top")
    fig.text(0.02, 1 - 0.47 / h, f"Simulated. {sub}", size=10.5, color=SOFT, va="top")
    fig.tight_layout(rect=(0, 0, 1, 1 - 0.75 / h))
