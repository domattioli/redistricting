"""Extra pictures for the Idaho explainer (2026-12-08): study area, one ReCom step, ordered-district box plot."""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import draw as D  # noqa: E402  (builds cells, outline, cities)
from redistricting_addons.ensemble import ROOT, load_state, recom_chain  # noqa: E402

OUT = D.OUT
S = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))


def clean(ax, title=None):
    ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    if title:
        ax.set_title(title, fontsize=10)


def cities(ax, size=6.5):
    for nm, (cx, cy) in D.CITIES.items():
        if nm in ("Nampa", "Meridian", "Caldwell"):
            continue
        ax.plot(cx, cy, "o", ms=2.5, color="#222222")
        ax.text(cx + 0.04, cy + 0.04, nm, fontsize=size, color="#222222")


def study_area():
    fig, axs = plt.subplots(1, 2, figsize=(10, 6.2))
    area_km2 = np.array([c.area for c in D.cells]) * (111.0 ** 2)  # degrees^2 (lon pre-scaled) to km^2
    dens = D.POP / np.maximum(area_km2, 1e-3)
    cm = plt.get_cmap("Greys")
    lv = np.log10(np.clip(dens, 0.5, 5000))
    for i in range(D.n):
        D.draw_geom(axs[0], D.cells[i], color=cm(0.1 + 0.85 * (lv[i] - np.log10(0.5)) / (np.log10(5000) - np.log10(0.5))), lw=0)
    for cl in D.county_lines:
        D.draw_geom(axs[0], cl, color="#7a9cc6", lw=0.4)
    sh = D.d24 / np.maximum(D.d24 + D.r24, 1e-9)
    for i in range(D.n):
        D.draw_geom(axs[1], D.cells[i], color=D.RB(D.NORM(sh[i])), lw=0)
    for ax, t in zip(axs, ["People per square km (log scale), county lines in blue", "2024 presidential vote by neighborhood"]):
        D.draw_geom(ax, D.outline.boundary, color="#222222", lw=1.0)
        cities(ax)
        clean(ax, t)
    sm = plt.cm.ScalarMappable(cmap=cm, norm=matplotlib.colors.LogNorm(0.5, 5000))
    fig.colorbar(sm, ax=axs[0], orientation="horizontal", fraction=0.04, pad=0.02).set_label("people per km²", fontsize=8)
    sm2 = plt.cm.ScalarMappable(cmap=D.RB, norm=D.NORM)
    cb = fig.colorbar(sm2, ax=axs[1], orientation="horizontal", fraction=0.04, pad=0.02)
    cb.set_ticks([0.1, 0.3, 0.5, 0.7, 0.9]); cb.set_ticklabels(["10% D", "30%", "50/50", "70%", "90% D"])
    fig.savefig(OUT / "study_area.png", dpi=130, bbox_inches="tight"); plt.close(fig)


def recom_step():
    g = load_state(ROOT / "site" / "data" / "ID.json", graph="census", sci=False)
    start = np.load(OUT / "senate.consensus.npy")
    ada = D.cty == [c["name"] for c in D.raw["counties"]].index("Ada")
    best = None
    for seed in range(200):
        nxt = next(recom_chain(g, start, 35, 1, 0.01, 1.0, seed)).copy()
        ch = np.unique(np.r_[start[nxt != start], nxt[nxt != start]])
        if len(ch) != 2:
            continue
        m = np.isin(start, ch)
        if ada[m].any() or m.sum() < 40:
            continue
        area = sum(D.cells[i].area for i in np.where(m)[0])
        if best is None or area > best[0]:
            best = (area, seed, nxt, ch)
    _, seed, nxt, ch = best
    m = np.isin(start, ch)
    xs, ys = D.x[m], D.y[m]
    box = (xs.min() - 0.4, xs.max() + 0.4, ys.min() - 0.3, ys.max() + 0.3)
    cols = ["#8fb9a8", "#f2c879"]
    fig, axs = plt.subplots(1, 3, figsize=(11, 4.6))
    titles = ["1. Pick two neighboring districts", "2. Merge them", "3. Cut the merged area into two equal halves"]
    for j, ax in enumerate(axs):
        lab = start if j < 2 else nxt
        for i in range(D.n):
            if not (box[0] - 0.5 <= D.x[i] <= box[1] + 0.5 and box[2] - 0.5 <= D.y[i] <= box[3] + 0.5):
                continue
            if lab[i] in ch:
                col = "#bbbbbb" if j == 1 else cols[list(ch).index(lab[i])]
            else:
                col = "#f4f4f4"
            D.draw_geom(ax, D.cells[i], color=col, lw=0.2, ec=col)
        for d, geom in D.districts(lab).items():
            if j == 1 and d in ch:
                continue
            D.draw_geom(ax, geom.boundary, color="#666666" if d not in ch else "#222222", lw=0.6 if d not in ch else 1.6)
        if j == 1:
            D.draw_geom(ax, D.shapely.union_all(D.cells[m].tolist()).boundary, color="#222222", lw=1.6)
        D.draw_geom(ax, D.outline.boundary, color="#222222", lw=1.0)
        ax.set_xlim(box[0], box[1]); ax.set_ylim(box[2], box[3])
        clean(ax, titles[j])
    fig.tight_layout()
    fig.savefig(OUT / "recom_step.png", dpi=130, bbox_inches="tight"); plt.close(fig)
    print("recom seed", seed, "districts", ch)


def boxplot():
    ens = json.loads((ROOT / "site/data/legislative/senate/ensembles/ID.census.json").read_text(encoding="utf-8"))
    q = np.asarray(ens["elections"]["pres2024"]["sorted_d_share_quantiles"])  # 35 x [5,25,50,75,95]
    off = np.sort(S["chambers"]["senate"]["official"]["lean"]["pres2024"]["shares"])
    con = np.sort(S["chambers"]["senate"]["consensus"]["lean"]["pres2024"]["shares"])
    k = len(q)
    xs = np.arange(1, k + 1)
    fig, ax = plt.subplots(figsize=(10, 4.6))
    ax.axhline(0.5, color="#888888", lw=0.8, ls="--")
    ax.text(0.8, 0.51, "50% (district flips to Democratic above this line)", fontsize=8, color="#555555")
    for i in range(k):
        ax.plot([xs[i], xs[i]], [q[i, 0], q[i, 4]], color="#9a9a9a", lw=1)
        ax.add_patch(plt.Rectangle((xs[i] - 0.3, q[i, 1]), 0.6, q[i, 3] - q[i, 1], fc="#d9d9d9", ec="#9a9a9a", lw=0.8))
        ax.plot([xs[i] - 0.3, xs[i] + 0.3], [q[i, 2]] * 2, color="#555555", lw=1.2)
    ax.plot(xs, off, "o", color="#2166ac", ms=5, label="Enacted map")
    ax.plot(xs, con, "D", color="#d95f02", ms=3.5, mfc="none", label="Consensus map")
    ax.set_xlim(0.3, k + 0.7); ax.set_ylim(0.05, 0.75)
    ax.set_xlabel("Districts, ordered from most Republican (1) to most Democratic (35)")
    ax.set_ylabel("Democratic share, 2024 president")
    ax.set_yticks([0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7]); ax.set_yticklabels([f"{t:.0%}" for t in ax.get_yticks()])
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.legend(frameon=False, loc="upper left", fontsize=9)
    ax.set_title("Grey boxes: middle half of 21,000 neutral maps (Plain); whiskers: 5th to 95th percentile", fontsize=9, color="#444444")
    fig.tight_layout()
    fig.savefig(OUT / "senate_boxplot.png", dpi=130); plt.close(fig)


if __name__ == "__main__":
    for f in sys.argv[1:] or ["study_area", "recom_step", "boxplot"]:
        globals()[f]()
    print("ok")
