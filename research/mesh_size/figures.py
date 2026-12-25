"""Figures of docs/mesh-size/result.md: python -m research.mesh_size.figures

mesh-to-map.png  Pennsylvania (a tuning state), seed 0: elements, the first map, the finished map.
finished-maps.png  the held-out comparisons, with the numbers of results/heldout_analysis.txt.
"""
import json
import re

import matplotlib
import numpy as np
from scipy.spatial import cKDTree

from research.mesh_size import common, elements, fields

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.path import Path as Outline  # noqa: E402

OUT = common.DATA_DIR.parents[1] / "docs" / "mesh-size"
PLAN = common.DATA_DIR.parents[1] / "research" / "mesh_size" / "results" / "heldout_analysis.txt"
INK, SOFT, BLUE, SURFACE = "#0b0b0b", "#52514e", "#2a78d6", "#fcfcfb"
FILLS = np.array([[205, 222, 240], [240, 222, 190], [207, 230, 208], [226, 212, 236], [240, 208, 204], [230, 230, 190]]) / 255
plt.rcParams.update({"font.family": "sans-serif", "font.size": 11, "text.color": INK, "axes.labelcolor": SOFT,
                     "xtick.color": SOFT, "ytick.color": INK, "figure.facecolor": SURFACE, "axes.facecolor": SURFACE})


def colours(labels, links, n):
    near = [set() for _ in range(n)]
    for a, b in labels[links]:
        if a != b:
            near[a].add(b)
            near[b].add(a)
    out = np.full(n, -1)
    for s in sorted(range(n), key=lambda s: -len(near[s])):
        used = [int((out[list(near[s])] == c).sum()) for c in range(len(FILLS))]
        out[s] = min(range(len(FILLS)), key=lambda c: (used[c], (out == c).sum()))
    return out


def mesh_to_map(abbr="PA", seed=0):
    state = common.load(abbr)
    h = fields.size_field(state, None, per_district=30, g=None)
    made = elements.build_elements(state, elements.loads(state, h), seed, county_lines=True, least=0.35)
    first = elements.start(state, seed, h, county_lines=True)
    done = np.asarray(common.polish(state, [common.finish(state, first, seed)], [seed])[0]["labels"])
    rings = json.loads((common.DATA_DIR / f"{abbr}.json").read_text(encoding="utf-8"))["outline"]
    rings = [np.array(r) for part in rings for r in part]
    low, high = np.vstack(rings).min(0), np.vstack(rings).max(0)
    xs, ys = np.arange(low[0] - 3, high[0] + 3, 0.5), np.arange(low[1] - 3, high[1] + 3, 0.5)
    grid = np.stack(np.meshgrid(xs, ys), -1)
    inside = np.zeros(grid.shape[:2], bool)
    for r in rings:
        inside ^= Outline(r).contains_points(grid.reshape(-1, 2)).reshape(inside.shape)
    unit = cKDTree(state.xy_km).query(grid)[1]
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.1), dpi=130)
    said = [f"1. Mesh: {made.max() + 1} blocks with equal people", f"2. First map: blocks joined to {state.k} districts",
            "3. Finished map, after the search"]
    for ax, labels, title in zip(axes, (made, first, done), said):
        lab = labels[unit]
        img = np.ones(grid.shape[:2] + (3,)) * matplotlib.colors.to_rgb(SURFACE)
        n = labels.max() + 1
        img[inside] = FILLS[colours(labels, state.links, n)][lab][inside]
        edge = np.zeros_like(inside)
        edge[:, 1:] |= lab[:, 1:] != lab[:, :-1]
        edge[1:] |= lab[1:] != lab[:-1]
        if n < 100:
            edge[:, :-1] |= edge[:, 1:]
        img[edge & inside] = matplotlib.colors.to_rgb("#33414a" if n < 100 else "#8796a0")
        ax.imshow(img, origin="lower", extent=(xs[0], xs[-1], ys[0], ys[-1]), interpolation="antialiased")
        for r in rings:
            ax.plot(*r.T, color="#33414a", lw=1)
        ax.set_title(title, fontsize=12, loc="left")
        ax.axis("off")
    fig.tight_layout()
    fig.savefig(OUT / "mesh-to-map.png")
    s = common.score(state, done)
    print(abbr, made.max() + 1, "elements; finished:", {k: s[k] for k in ("all_whole", "worst_deviation_pct", "counties_split")})


def finished_maps():
    rows = []
    text = PLAN.read_text(encoding="utf-8").split("family A, cost")[1].split("family A, pp_mean")[0]
    names = {"elements-30/people+county": "Blocks", "cells/people": "Cells around centres"}
    against = {"metis/none": "METIS", "page/none": "start of the State solver page"}
    number = r"([+-]\d+\.\d+)"
    for m in re.finditer(rf"A\s+(\S+)\s+(\S+)\s+pol\s+{number}\s+median\s+\S+\s+\[{number}, {number}\]", text):
        rows.append((f"{names[m[1]]} against {against[m[2]]}", *map(float, m.groups()[2:])))
    assert len(rows) == 4
    fig, ax = plt.subplots(figsize=(9.5, 3.3), dpi=130)
    ax.axvspan(-2, 2, color="#e9e8e4", lw=0)
    ax.axvline(0, color=SOFT, lw=1)
    for i, (_, mean, low, high) in enumerate(rows):
        ax.plot([low, high], [i, i], color=BLUE, lw=2, solid_capstyle="round")
        ax.plot(mean, i, "o", color=BLUE, ms=9, mec=SURFACE, mew=2)
        ax.text(3.35, i, f"{mean:+.1f}%", va="center", color=INK)
    ax.set_yticks(range(4), [r[0] for r in rows])
    ax.set_ylim(3.6, -0.9)
    ax.set_xlim(-3, 4)
    ax.set_xticks([-2, -1, 0, 1, 2], ["-2%", "-1%", "0", "+1%", "+2%"])
    ax.text(0.06, -0.6, "grey: too small to matter", color=SOFT, fontsize=9.5, va="center")
    ax.set_xlabel("Cost of the finished map (left: mesh better, right: mesh worse)")
    ax.tick_params(length=0)
    for side in ax.spines.values():
        side.set_visible(False)
    ax.set_title("No clear gain from a mesh as the start", loc="left", fontsize=12.5)
    fig.text(0.01, 0.01, "Mean over 31 or 32 states not used for tuning, with 95% interval.", color=SOFT, fontsize=9)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(OUT / "finished-maps.png")


if __name__ == "__main__":
    finished_maps()
    mesh_to_map()
