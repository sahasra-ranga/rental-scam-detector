"""Bar charts for the risk points and for the fair-price explanation."""
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator

BLUE, RED = "#257de0", "#ec4647"
PLUM, CARD = "#6D2E5B", "#FFFDF8"      # match the demo page
INK, GREY, GRID = "#191919", "#666666", "#e6e6e6"


def _bar_chart(labels, values, colors, value_labels, title, xlabel):
    fig = Figure(figsize=(8, 1.5 + 0.45 * len(labels)), layout="constrained", facecolor=CARD)
    ax = fig.subplots()
    ax.set_facecolor(CARD)
    ax.barh(range(len(labels)), values, color=colors, height=0.5, zorder=2)
    ax.set_yticks(range(len(labels)), labels, color=INK)
    ax.invert_yaxis()                      # biggest at the top
    span = max(map(abs, values))
    for i, (value, text) in enumerate(zip(values, value_labels)):
        ax.text(value + (0.015 if value >= 0 else -0.015) * span * 2, i, text,
                va="center", ha="left" if value >= 0 else "right", color=INK,
                parse_math=False)          # so "S$" isn't read as a formula
    ax.margins(x=0.16)
    ax.axvline(0, color=GREY, linewidth=1, zorder=3)
    ax.grid(axis="x", color=GRID, linewidth=1, zorder=0)
    ax.set_axisbelow(True)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, labelcolor=INK)
    ax.tick_params(axis="x", labelcolor=GREY)
    ax.set_xlabel(xlabel, color=GREY, parse_math=False)
    ax.set_title(title, loc="left", color=INK, fontsize=12, parse_math=False)
    return fig, ax


def points_chart(report):
    """Which warning signs pushed the score up. None if there were no points."""
    if not report["reasons"]:
        return None
    labels = [r["label"] for r in report["reasons"]]
    values = [r["points"] for r in report["reasons"]]
    fig, ax = _bar_chart(labels, values, PLUM, [f"+{v}" for v in values],
                         f"{report['level']} risk: {report['points']} points", "Points added")
    ax.set_xlim(0, max(values) * 1.15)
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    return fig


def price_chart(explanation):
    """What moved the fair price up (red) or down (blue) from the average."""
    parts = explanation["parts"]
    values = list(parts.values())
    colors = [RED if v >= 0 else BLUE for v in values]
    texts = [f"{'+' if v >= 0 else '-'}S${abs(v):,.0f}" for v in values]
    title = (f"Fair price S${explanation['fair']:,.0f}, starting from an "
             f"average of S${explanation['average']:,.0f}")
    fig, _ = _bar_chart(list(parts), values, colors, texts, title,
                        "S$ a month: raises the fair price (red), lowers it (blue)")
    return fig


def importance_chart(importance):
    """Average size of each feature's effect across many flats."""
    values = list(importance.values())
    fig, ax = _bar_chart(list(importance), values, BLUE, [f"S${v:,.0f}" for v in values],
                         "What the fair-price model relies on most",
                         "Average effect on the estimate, S$ a month (mean absolute SHAP value)")
    ax.set_xlim(0, max(values) * 1.15)
    return fig
