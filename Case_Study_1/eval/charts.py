"""README charts from saved eval results.  python -m eval.charts   -> docs/charts/*.png

Palette: reference categorical slots 1 (blue, v1) and 2 (orange, v2). Orange is <3:1 on white, so every
bar carries a direct value label (relief rule); grid/axes are recessive; one axis per chart.
"""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .run_eval import RESULTS, ROOT

OUT = ROOT / "docs" / "charts"
C = {"v1": "#257de0", "v2": "#f47230"}
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": MUTED, "xtick.color": MUTED,
                     "ytick.color": MUTED, "text.color": INK, "axes.spines.top": False, "axes.spines.right": False})


def latest(split):
    out = {}
    for f in sorted(RESULTS.glob(f"*_v?_{split}.json")):
        d = json.loads(f.read_text())
        out[d["version"]] = d
    return out


def style(ax):
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)


def kpi_bars():
    r = latest("heldout")
    if len(r) < 2:
        return
    keys = [("precision_at_k", "Precision@5"), ("recall_at_k", "Recall@5"), ("mrr", "MRR"), ("hit_at_1", "Hit@1"),
            ("answer_point_coverage", "Answer-point\ncoverage")]
    fig, ax = plt.subplots(figsize=(8, 3.8))
    w = 0.36
    for j, v in enumerate(("v1", "v2")):
        xs = [i + (j - 0.5) * w for i in range(len(keys))]
        vals = [r[v]["metrics"][k] for k, _ in keys]
        bars = ax.bar(xs, vals, w - 0.03, color=C[v], label=v)
        for b, val in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, val + 0.015, f"{val:.2f}", ha="center", fontsize=9)
    ax.set_xticks(range(len(keys)), [l for _, l in keys])
    ax.set_ylim(0, 1.1)
    ax.set_title(f"Held-out golden set (n={r['v1']['metrics']['n']}): v1 baseline vs v2", loc="left", fontsize=11)
    ax.legend(frameon=False, loc="upper right", ncol=2)
    style(ax)
    fig.tight_layout()
    fig.savefig(OUT / "kpi_v1_vs_v2.png", dpi=150)


def threshold_curves():
    f = RESULTS / "sweep.json"
    if not f.exists():
        return
    sw = json.loads(f.read_text())
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6))
    for ax, v in zip(axes, ("v1", "v2")):
        cur = sw["threshold_curve"][v]
        x = [c["threshold"] for c in cur]
        ax.plot(x, [c["false_idk"] for c in cur], color="#257de0", lw=2, label="false 'I don't know'")
        ax.plot(x, [c["unsupported"] for c in cur], color="#f47230", lw=2, label="answered but should refuse")
        ch = sw["chosen_threshold"][v]
        ax.axvline(ch, color=MUTED, ls="--", lw=1)
        ax.text(ch, 1.04, f" chosen {ch}", color=INK, fontsize=9, va="bottom")
        ax.set_title(f"{v}: gate threshold sweep (tune split)", loc="left", fontsize=10, pad=14)
        ax.set_ylim(0, 1.05)
        ax.set_xlabel("cosine floor" if v == "v1" else "re-ranker logit floor")
        style(ax)
    axes[0].set_ylabel("error rate")
    axes[0].legend(frameon=False, fontsize=8, loc="center left")
    fig.tight_layout()
    fig.savefig(OUT / "threshold_sweep.png", dpi=150)


def chunking_bars():
    f = RESULTS / "sweep.json"
    sw = json.loads(f.read_text()) if f.exists() else {}
    if "chunking" not in sw:
        return
    names = list(sw["chunking"])
    fig, ax = plt.subplots(figsize=(8, 3.6))
    w = 0.36
    for j, v in enumerate(("v1", "v2")):
        xs = [i + (j - 0.5) * w for i in range(len(names))]
        vals = [sw["chunking"][n][v]["recall"] for n in names]
        bars = ax.bar(xs, vals, w - 0.03, color=C[v], label=v)
        for b, val in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, val + 0.015, f"{val:.2f}", ha="center", fontsize=9)
    ax.set_xticks(range(len(names)), [f"{n}\n({sw['chunking'][n]['n_chunks']} chunks)" for n in names])
    ax.set_ylim(0, 1.1)
    ax.set_ylabel("Recall@5 (tune split)")
    ax.set_title("Chunking: source-type-aware vs one fixed window", loc="left", fontsize=11)
    ax.legend(frameon=False, ncol=2, loc="upper right")
    style(ax)
    fig.tight_layout()
    fig.savefig(OUT / "chunking_ablation.png", dpi=150)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    kpi_bars(); threshold_curves(); chunking_bars()
    print("charts ->", OUT)
