#!/usr/bin/env python3
"""Draw docs/staple/*.png from the caches written by scripts/staple_analysis.py.

    python scripts/staple_figures.py --data-root ../pr4 --cache /tmp/mapstaple [--only cores,official,...]
"""
from __future__ import annotations

import argparse
import json
import pickle
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.collections import LineCollection, PolyCollection  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mapstaple import experiments as E  # noqa: E402
from mapstaple.data import FAMILY_ORDER, load  # noqa: E402
from mapstaple.render import cells, district_lines, greedy_colors  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "docs" / "staple"
CAT = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
GREY = "#dcdcdc"
INK, INK2 = "#191919", "#666666"
FAM_COL = {"plain ReCom": "#257de0", "communities & admin units": "#00b894", "physical geography": "#008a17",
           "social ties": "#ee7fac", "mesh solver": "#f47230", "enacted": "#ec4647"}
BLUES = LinearSegmentedColormap.from_list("b", ["#f4f8fd", "#9dc8f7", "#338ced", "#1757ac", "#0e3d7e"])
STATE_NAMES = {"PA": "Pennsylvania", "NC": "North Carolina", "TX": "Texas", "WI": "Wisconsin"}
plt.rcParams.update({"font.size": 9, "axes.titlesize": 9.5, "axes.edgecolor": INK2, "axes.labelcolor": INK,
                     "xtick.color": INK2, "ytick.color": INK2, "font.family": "DejaVu Sans",
                     "figure.facecolor": "white", "savefig.facecolor": "white"})


def short(name):
    return (name.replace("compact seed", "solver compact s").replace("balance seed", "solver balance s")
            .replace(" typical", " (typical)").replace(" final ", " final"))


class Geo:
    def __init__(self, S):
        self.S = S
        self.cells = cells(S.x, S.y, S.outline)
        # zero-population units are mostly water block groups (lakes, coastal water): not drawn
        self.cells = [c if p > 0 else np.zeros((0, 2)) for c, p in zip(self.cells, S.pop)]

    def fill(self, ax, colors, lw=0):
        keep = [i for i, c in enumerate(self.cells) if len(c)]
        colors = np.asarray(colors)[keep]
        pc = PolyCollection([self.cells[i] for i in keep], facecolors=colors, edgecolors=colors if lw == 0 else "white",
                            linewidths=0.15 if lw == 0 else lw)
        ax.add_collection(pc)
        self.frame(ax)

    def lines(self, ax, lab, color=INK, lw=0.7, alpha=1.0):
        seg = district_lines(self.cells, lab)
        if len(seg):
            ax.add_collection(LineCollection(seg, colors=color, linewidths=lw, alpha=alpha))

    def frame(self, ax):
        allp = np.concatenate([c for c in self.cells if len(c)])
        lo, hi = allp.min(0), allp.max(0)
        ax.set_xlim(lo[0] - 3, hi[0] + 3)
        ax.set_ylim(lo[1] - 3, hi[1] + 3)
        ax.set_aspect("equal")
        ax.axis("off")


def dist_colors(lab, S, k):
    col = greedy_colors(lab, S.edges if len(S.edges) else np.zeros((0, 2), int), k)
    return np.array([matplotlib.colors.to_rgb(CAT[c % len(CAT)]) for c in col])


def tiers(colors, conf):
    """Solid colour for cores (>= 0.9), a pale tint for 0.75-0.9, grey for the contested band."""
    g = np.array(matplotlib.colors.to_rgb(GREY))
    out = np.tile(g, (len(conf), 1))
    core = conf >= E.CORE
    lik = (conf >= 0.75) & ~core
    out[core] = colors[core]
    out[lik] = colors[lik] * 0.45 + 0.55
    return out


def load_cache(cache, st):
    with open(Path(cache) / f"{st}.featured.pkl", "rb") as f:
        return pickle.load(f)


# ----------------------------------------------------------------------------------------------- figures

def fig_raters(st, o, G):
    S, k = G.S, o["k"]
    dc = dist_colors(o["labels"], S, k)
    names = [r[0] for r in o["raters"]]
    pick = [i for i, n in enumerate(names) if n.endswith("typical") or n in ("compact seed 1", "balance seed 1")
            or n.startswith("social ties")]
    panels = [(names[i], o["raters"][i][2], o["D"][i]) for i in pick] + \
             [("enacted map (held out)", "enacted", o["official"]), ("STAPLE consensus", "consensus", o["labels"])]
    nc = 5
    nr = int(np.ceil(len(panels) / nc))
    fig, axs = plt.subplots(nr, nc, figsize=(nc * 3.2, nr * 3.0 * _aspect(S)))
    for ax, (name, fam, lab) in zip(axs.flat, panels):
        G.fill(ax, dc[lab])
        G.lines(ax, lab, lw=0.4)
        ax.set_title(short(name), color=FAM_COL.get(fam, INK), fontweight="bold" if fam in ("enacted", "consensus")
                     else "normal")
    for ax in list(axs.flat)[len(panels):]:
        ax.axis("off")
    fig.suptitle(f"{STATE_NAMES.get(st, st)}: the rater maps, renumbered to the consensus (same colour = same "
                 "consensus district)\ntitle colour = method family: " +
                 ", ".join(f"{f}" for f in FAMILY_ORDER), fontsize=10, color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(OUT / f"{st}_raters.png", dpi=110)
    plt.close(fig)


def _aspect(S):
    return float(np.clip(np.ptp(S.y) / np.ptp(S.x), 0.45, 1.2))


def fig_cores(st, o, G):
    S, k = G.S, o["k"]
    V = o["vote"].astype(float)
    W = o["W"].astype(float)
    pop = S.pop
    dc = dist_colors(o["labels"], S, k)
    fig, axs = plt.subplots(2, 3, figsize=(13, 8.4 * _aspect(S) + 1.4))
    ax = axs[0, 0]
    G.fill(ax, dc[o["labels"]])
    G.lines(ax, o["labels"], lw=0.5)
    ax.set_title("(a) STAPLE consensus (most likely district)")
    ax = axs[0, 1]
    vl = V.argmax(1)
    col = dc[vl].copy()
    diff = vl != o["labels"]
    col[diff] = (0.1, 0.1, 0.1)
    G.fill(ax, col)
    ax.set_title(f"(b) weighted majority vote; black = differs from (a)\n"
                 f"({pop[diff].sum() / pop.sum():.1%} of people)")
    ax = axs[0, 2]
    conf = V.max(1)
    G.fill(ax, BLUES(conf))
    G.lines(ax, o["labels"], color="white", lw=0.5)
    ax.set_title("(c) agreement: share of method weight that\nputs each block group in its consensus district")
    sm = plt.cm.ScalarMappable(cmap=BLUES, norm=plt.Normalize(0, 1))
    fig.colorbar(sm, ax=ax, fraction=0.035, pad=0.01)
    ax = axs[1, 0]
    core = conf >= E.CORE
    likely = (conf >= 0.75) & ~core
    G.fill(ax, tiers(dc[o["labels"]], conf))
    G.lines(ax, o["labels"], color=INK2, lw=0.35)
    ax.set_title(f"(d) people in cores >= 0.9 (solid) {pop[core].sum() / pop.sum():.0%}, "
                 f"0.75-0.9 (pale) {pop[likely].sum() / pop.sum():.0%},\ncontested band (grey) "
                 f"{pop[~core & ~likely].sum() / pop.sum():.0%}")
    ax = axs[1, 1]
    coreS = W.max(1) >= E.CORE
    col = np.where(coreS[:, None], dc[o["labels"]], matplotlib.colors.to_rgb(GREY))
    G.fill(ax, col)
    ax.set_title(f"(e) the same, using the raw STAPLE posterior:\n{pop[coreS].sum() / pop.sum():.0%} 'certain' "
                 "(overconfident, see calibration figure)")
    ax = axs[1, 2]
    e = o["edges"]
    p = e["vote_cut"].astype(float)
    m = p > 0.1
    segs = np.stack([np.column_stack([S.x[e["e"][m, 0]], S.y[e["e"][m, 0]]]),
                     np.column_stack([S.x[e["e"][m, 1]], S.y[e["e"][m, 1]]])], 1)
    segs = segs.transpose(0, 1, 2)
    G.fill(ax, np.tile(matplotlib.colors.to_rgb("#f6f6f6"), (len(pop), 1)))
    lc = LineCollection(segs, colors=BLUES(np.clip(p[m], 0, 1)), linewidths=0.6 + 2.6 * p[m])
    ax.add_collection(lc)
    ax.set_title("(f) label-free view: share of method weight that\ndraws a district line between two neighbours")
    fig.colorbar(sm, ax=ax, fraction=0.035, pad=0.01)
    fig.suptitle(f"{STATE_NAMES.get(st, st)}: {len(o['raters'])} maps from {len({r[1] for r in o['raters']})} "
                 "methods fused; where they agree and where they do not", fontsize=11, color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(OUT / f"{st}_cores.png", dpi=110)
    plt.close(fig)


def fig_official(st, o, G):
    S, k = G.S, o["k"]
    V = o["vote"].astype(float)
    pop = S.pop
    dc = dist_colors(o["labels"], S, k)
    nb = len(o["held_out"])
    if _aspect(S) < 0.75:   # wide state: map above, bars below
        h_map = 11 * _aspect(S)
        fig, (a1, a2) = plt.subplots(2, 1, figsize=(11, h_map + 0.16 * nb + 1.6),
                                     gridspec_kw={"height_ratios": [h_map, 0.16 * nb]})
    else:
        fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, max(5.6 * _aspect(S), 0.16 * nb) + 0.8),
                                     gridspec_kw={"width_ratios": [1.6, 1]})
    core = V.max(1) >= E.CORE
    split = E.split_units(o["official"], V, pop)
    col = np.where(core[:, None], np.array(dc[o["labels"]]) * 0.35 + 0.65, matplotlib.colors.to_rgb("#f4f4f4"))
    col[split] = matplotlib.colors.to_rgb("#ec4647")
    G.fill(a1, col)
    G.lines(a1, o["official"], color=INK, lw=0.8)
    ho = o["held_out"]
    off = ho[0]
    a1.set_title(f"Enacted map lines (black) over the consensus cores (tinted); red = core people the enacted\n"
                 f"map puts outside the district holding most of their core: {off['core_split']:.0%} of core "
                 f"population", fontsize=9)
    rows = sorted(ho, key=lambda r: r["core_split"])
    y = np.arange(len(rows))
    a2.barh(y, [r["core_split"] * 100 for r in rows], color=[FAM_COL.get(r["family"], INK2) for r in rows],
            height=0.72)
    a2.set_yticks(y, [short(r["name"]) for r in rows], fontsize=6.5)
    for t, r in zip(a2.get_yticklabels(), rows):
        if r["family"] == "enacted":
            t.set_fontweight("bold")
            t.set_color("#ec4647")
    a2.set_xlabel("% of core population split off (each map held out of its own consensus)")
    a2.spines[["top", "right"]].set_visible(False)
    a2.grid(axis="x", color="#eeeeee")
    a2.set_axisbelow(True)
    neu = [r["core_split"] for r in ho[1:]]
    a2.set_title(f"Enacted {off['core_split']:.0%} vs methods: median {np.median(neu):.0%}, "
                 f"max {max(neu):.0%}", fontsize=9)
    fig.suptitle(f"{STATE_NAMES.get(st, st)}: does the enacted map ({o['official_label']}) cut through areas the "
                 "methods agree belong together?", fontsize=10.5, color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(OUT / f"{st}_official.png", dpi=110)
    plt.close(fig)


def fig_reliability(states, cache):
    fig, axs = plt.subplots(len(states), 1, figsize=(11, 2.9 * len(states)))
    for ax, st in zip(np.atleast_1d(axs), states):
        o = load_cache(cache, st)
        ho = o["held_out"]
        rows = sorted(ho, key=lambda r: -r["expected_accuracy"])
        x = np.arange(len(rows))
        ax.bar(x, [r["expected_accuracy"] for r in rows], color=[FAM_COL.get(r["family"], INK2) for r in rows],
               width=0.75)
        ax.set_xticks(x, [short(r["name"]) for r in rows], rotation=60, ha="right", fontsize=6.5)
        for t, r in zip(ax.get_xticklabels(), rows):
            if r["family"] == "enacted":
                t.set_color("#ec4647")
                t.set_fontweight("bold")
        ax.set_ylim(0, 1)
        ax.set_ylabel("held-out agreement")
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", color="#eeeeee")
        ax.set_axisbelow(True)
        rank = np.mean([r["expected_accuracy"] < ho[0]["expected_accuracy"] for r in ho[1:]])
        ax.set_title(f"{STATE_NAMES.get(st, st)}: enacted map {ho[0]['expected_accuracy']:.2f}, "
                     f"better than {rank:.0%} of method maps", loc="left")
    handles = [matplotlib.patches.Patch(color=c, label=f) for f, c in FAM_COL.items()]
    fig.legend(handles=handles, loc="upper center", ncol=6, frameon=False, fontsize=8)
    fig.suptitle("\nHow well each map agrees with the consensus of the OTHER methods (its whole method family left out; "
                 "the enacted map is never in the fit)", fontsize=10, y=0.985, color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(OUT / "reliability.png", dpi=110)
    plt.close(fig)


def fig_calibration(states, cache):
    fig, axs = plt.subplots(1, len(states), figsize=(3.4 * len(states), 3.9), sharey=True)
    for ax, st in zip(np.atleast_1d(axs), states):
        c = load_cache(cache, st)["calib"]
        ax.plot([0, 1], [0, 1], color="#bbbbbb", lw=1, ls="--")
        for key, lab, colr in (("curve_raw", "STAPLE posterior", "#ec4647"),
                               ("curve_tau", "STAPLE tempered (best tau)", "#f2a600"),
                               ("curve_vote", "weighted vote share", "#257de0")):
            cv = np.array(c[key])
            ax.plot(cv[:, 0], cv[:, 1], color=colr, lw=2, label=lab)
            ax.scatter(cv[:, 0], cv[:, 1], s=8 + 220 * cv[:, 2], color=colr, edgecolor="white", lw=0.8, zorder=3)
        ax.set_xlim(0.2, 1.02)
        ax.set_ylim(0.0, 1.02)
        ax.set_xlabel("confidence the fit gives")
        ax.set_title(f"{STATE_NAMES.get(st, st)}\nheld-out log-lik: vote {c['vote_ll']:.2f}, STAPLE "
                     f"{c['staple_ll'][0]:.2f}\n(tempered {max(c['staple_ll']):.2f}, predictive {c['pred_ll']:.2f})",
                     fontsize=8)
        ax.spines[["top", "right"]].set_visible(False)
    np.atleast_1d(axs)[0].set_ylabel("how often a held-out method agrees")
    np.atleast_1d(axs)[0].legend(fontsize=7, frameon=False, loc="upper left")
    fig.suptitle("Is the confidence honest? Each method family is left out in turn; dots on the dashed line = "
                 "calibrated (dot size = population)", fontsize=10, color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    fig.savefig(OUT / "calibration.png", dpi=110)
    plt.close(fig)


def fig_stability(states, cache):
    fig, axs = plt.subplots(2, len(states), figsize=(4.4 * len(states), 10),
                            gridspec_kw={"height_ratios": [1, 1.5]})
    for j, st in enumerate(states):
        o = load_cache(cache, st)
        stb = o["stability"]
        ax = axs[0, j]
        fams = [f for f in FAMILY_ORDER if f in stb["lofo"]]
        vals = [stb["lofo"][f]["core_stability"] for f in fams]
        starts = np.mean([s["core_stability"] for s in stb["starts"]])
        ax.barh(np.arange(len(fams)), vals, color=[FAM_COL[f] for f in fams], height=0.7)
        ax.barh([len(fams)], [starts], color="#999999", height=0.7)
        ax.set_yticks(np.arange(len(fams) + 1), [f"without {f}".replace("communities & admin units", "communities\n& admin units")
                                                  for f in fams] + ["5 random starts"], fontsize=7)
        ax.set_xlim(0, 1)
        ax.invert_yaxis()
        for i, v in enumerate(vals + [starts]):
            ax.text(v + 0.02, i, f"{v:.0%}", va="center", fontsize=7, color=INK)
        ax.set_title(f"{STATE_NAMES.get(st, st)}: cores ({o['core_vote']:.0%} of people)\nthat survive a change",
                     fontsize=8.5)
        ax.spines[["top", "right"]].set_visible(False)
        ax = axs[1, j]
        fm = stb["family_matrix"]
        M = np.array(fm["same_district_on_shared_cores"], float)
        Sh = np.array(fm["shared_core_pop"], float)
        names = fm["names"]
        ax.imshow(np.where(np.isnan(M), 0, M), cmap=BLUES, vmin=0, vmax=1)
        for a in range(len(names)):
            for b in range(len(names)):
                t = "-" if np.isnan(M[a, b]) else f"{M[a, b]:.0%}\n({Sh[a, b]:.0%})"
                ax.text(b, a, t, ha="center", va="center", fontsize=7,
                        color="white" if (not np.isnan(M[a, b]) and M[a, b] > 0.6) else INK)
        ab = [n.replace("communities & admin units", "communities\n& admin").replace("physical geography",
              "geography").replace("mesh solver", "solver") for n in names]
        ax.set_xticks(range(len(names)), ab, fontsize=6.5, rotation=45, ha="right")
        ax.set_yticks(range(len(names)), ab, fontsize=6.5)
        ax.set_title("each family voting alone: of the people in\ncores of both families, share given the same\n"
                     "district (in brackets: share of all people)", fontsize=8)
    fig.suptitle("Are the cores real or an artefact of who was asked? Leave a family out, restart, or let each "
                 "family vote alone", fontsize=10, color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(OUT / "stability.png", dpi=110)
    plt.close(fig)


def fig_analogy(st, o, G):
    S = G.S
    V = o["vote"].astype(float)
    fig, axs = plt.subplots(1, 3, figsize=(13, 4.6 * _aspect(S) + 0.8))
    ax = axs[0]
    G.fill(ax, np.tile(matplotlib.colors.to_rgb("#ececec"), (len(S.pop), 1)))
    names = [r[0] for r in o["raters"]]
    pick = [i for i, n in enumerate(names) if n.endswith("typical") or n in ("compact seed 1", "balance seed 1")
            or n.startswith("social ties")]
    for i in pick:
        G.lines(ax, o["D"][i], color=FAM_COL[o["raters"][i][2]], lw=0.9, alpha=0.75)
    ax.set_title(f"1. {len(pick)} 'annotators' draw their lines\n(colour = method family)")
    ax = axs[1]
    G.fill(ax, BLUES(V.max(1)))
    ax.set_title("2. per block group: how much of the\nmethod weight agrees (dark = all)")
    ax = axs[2]
    dc = dist_colors(o["labels"], S, o["k"])
    G.fill(ax, tiers(dc[o["labels"]], V.max(1)))
    ax.set_title("3. 'this area is a district': cores (solid, >= 0.9),\npale 0.75-0.9, contested band (grey)")
    handles = [matplotlib.lines.Line2D([], [], color=FAM_COL[f], lw=2, label=f) for f in FAMILY_ORDER]
    fig.legend(handles=handles, loc="lower center", ncol=5, frameon=False, fontsize=8)
    fig.suptitle(f"The segmentation analogy, {STATE_NAMES.get(st, st)}: several raters outline a latent structure; "
                 "the outlines disagree, so where do the interiors agree?", fontsize=10.5, color=INK)
    fig.tight_layout(rect=(0, 0.06, 1, 0.93))
    fig.savefig(OUT / "analogy.png", dpi=110)
    plt.close(fig)


def fig_synthetic(trials=20):
    from mapstaple import synthetic as Sy
    sig = [1.5, 3, 5, 7, 9, 12, 15]
    A = [Sy.scenario_quality(s, trials=trials) for s in sig]
    ms = [0, 1, 2, 3, 4, 5, 6, 7]
    B = [Sy.scenario_correlated(m, trials=trials) for m in ms]
    cal = Sy.calibration(trials=trials)
    fig, axs = plt.subplots(1, 3, figsize=(14, 4.2))
    style = {"vote": ("majority vote", "#257de0"), "staple": ("STAPLE", "#ec4647"),
             "best_rater": ("best single rater (oracle)", "#999999"), "mean_rater": ("average rater", "#cccccc"),
             "vote_grouped": ("vote, group weights", "#6aabf1"), "staple_grouped": ("STAPLE, group weights",
                                                                                     "#f47230")}
    ax = axs[0]
    for key in ("mean_rater", "best_rater", "vote", "staple"):
        m = np.array([a[key].mean() for a in A]) * 100
        lo = np.array([np.percentile(a[key], 25) for a in A]) * 100
        hi = np.array([np.percentile(a[key], 75) for a in A]) * 100
        ax.plot(sig, m, marker="o", ms=4, lw=2, color=style[key][1], label=style[key][0])
        ax.fill_between(sig, lo, hi, color=style[key][1], alpha=0.15, lw=0)
    ax.set_xlabel("noise of the 6 poor raters (centre offset, cells); 3 good raters at 1.5")
    ax.set_ylabel("% of cells wrong vs planted truth")
    ax.set_title("A. raters of unequal quality, independent errors")
    ax.legend(frameon=False, fontsize=7.5)
    ax = axs[1]
    for key in ("vote", "staple", "vote_grouped", "staple_grouped"):
        m = np.array([b[key].mean() for b in B]) * 100
        ax.plot(ms, m, marker="o", ms=4, lw=2, color=style[key][1], label=style[key][0],
                ls="--" if "grouped" in key else "-")
    ax.set_xlabel("raters (of 9) that share one systematic bias")
    ax.set_ylabel("% of cells wrong vs planted truth")
    ax.set_title("B. correlated raters (one sampler, several maps)")
    ax.legend(frameon=False, fontsize=7.5)
    ax = axs[2]
    ax.plot([0, 1], [0, 1], color="#bbbbbb", ls="--", lw=1)
    for key, colr in (("staple", "#ec4647"), ("vote", "#257de0")):
        cv = np.array(cal[key])
        ax.plot(cv[:, 0], cv[:, 1], marker="o", color=colr, lw=2, label=style[key][0])
    ax.set_xlabel("confidence")
    ax.set_ylabel("observed accuracy vs planted truth")
    ax.set_title("C. calibration when a truth exists (A at noise 6)")
    ax.legend(frameon=False, fontsize=7.5)
    for a in axs:
        a.spines[["top", "right"]].set_visible(False)
    fig.suptitle("Sanity check only: a planted truth on a 48x48 grid, 6 districts, 20 trials (bands = middle 50%). "
                 "Real maps have no known truth.", fontsize=10, color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(OUT / "synthetic.png", dpi=110)
    plt.close(fig)
    return {"quality": {str(s): {k: float(v.mean()) for k, v in a.items()} for s, a in zip(sig, A)},
            "correlated": {str(m): {k: float(v.mean()) for k, v in b.items()} for m, b in zip(ms, B)},
            "calibration": cal}


def fig_national(cache):
    with open(Path(cache) / "national.pkl", "rb") as f:
        nat = pickle.load(f)
    sts = sorted(nat, key=lambda s: -nat[s]["k"])
    methods = ["plain ReCom", "counties whole", "ZIP areas whole", "towns whole", "school districts whole",
               "rivers & ridges", "watersheds", "social ties", "mesh solver (compact)", "mesh solver (balance)",
               "enacted"]
    sup = np.full((len(sts), len(methods)), np.nan)
    spl = np.full_like(sup, np.nan)
    for i, st in enumerate(sts):
        for j, m in enumerate(methods):
            rs = [r for r in nat[st]["held_out"] if r["scheme"] == m]
            if rs:
                sup[i, j] = np.mean([r["expected_accuracy"] for r in rs])
                spl[i, j] = np.mean([r["core_split"] for r in rs])
    # relative to the state's median method, so states with many districts are comparable
    rel = sup - np.nanmedian(sup[:, :-1], axis=1, keepdims=True)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 0.2 * len(sts) + 2.4), gridspec_kw={"width_ratios": [2, 1]})
    div = LinearSegmentedColormap.from_list("d", ["#ec4647", "#f5b5b5", "#efefef", "#9dc8f7", "#1757ac"])
    im = a1.imshow(rel, cmap=div, vmin=-0.2, vmax=0.2, aspect="auto")
    a1.set_xticks(range(len(methods)), [m.replace("mesh solver", "solver") for m in methods], rotation=40,
                  ha="right", fontsize=7.5)
    a1.set_yticks(range(len(sts)), [f"{s} ({nat[s]['k']})" for s in sts], fontsize=6.5)
    a1.get_xticklabels()[-1].set_color("#ec4647")
    fig.colorbar(im, ax=a1, orientation="horizontal", fraction=0.025, pad=0.09, aspect=40,
                 label="held-out agreement minus the state's median method (blank = no usable map)")
    a1.set_title("Each method's map vs the consensus of the other method families, by state (k = districts)")
    med = np.nanmedian(rel, axis=0)
    order = np.argsort(med)
    y = np.arange(len(methods))
    q1 = np.nanpercentile(rel, 25, axis=0)[order]
    q3 = np.nanpercentile(rel, 75, axis=0)[order]
    a2.hlines(y, q1, q3, color="#bbbbbb", lw=3)
    a2.plot(med[order], y, "o", color=INK, ms=5)
    a2.set_yticks(y, [methods[i].replace("mesh solver", "solver") for i in order], fontsize=7.5)
    for t, i in zip(a2.get_yticklabels(), order):
        if methods[i] == "enacted":
            t.set_color("#ec4647")
    a2.axvline(0, color="#999999", lw=0.8)
    a2.set_xlabel("median across states (bar = middle 50%)")
    a2.set_title(f"National ranking, {len(sts)} states")
    a2.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "national_methods.png", dpi=110)
    plt.close(fig)
    return {"states": sts, "methods": methods, "median_rel_support": dict(zip(methods, map(float, med))),
            "support": {st: dict(zip(methods, [None if np.isnan(v) else round(float(v), 3) for v in sup[i]]))
                        for i, st in enumerate(sts)},
            "core_split": {st: dict(zip(methods, [None if np.isnan(v) else round(float(v), 3) for v in spl[i]]))
                           for i, st in enumerate(sts)},
            "core_vote": {st: round(nat[st]["core_vote"], 3) for st in sts},
            "core_staple": {st: round(nat[st]["core_staple"], 3) for st in sts},
            "lofo": {st: nat[st]["lofo_core_stability"] for st in sts}}


def summary_featured(states, cache):
    out = {}
    for st in states:
        o = load_cache(cache, st)
        ho = o["held_out"]
        neu = [r for r in ho[1:]]
        out[st] = {"k": o["k"], "n_maps": len(o["raters"]), "official": o["official_label"],
                   "core_pop_vote": round(o["core_vote"], 3), "core_pop_staple_raw": round(o["core_staple"], 3),
                   "calibration": {k: (round(v, 3) if isinstance(v, float) else v) for k, v in o["calib"].items()
                                   if not k.startswith("curve")},
                   "enacted": {"support": round(ho[0]["expected_accuracy"], 3), "core_split": round(ho[0]["core_split"], 3)},
                   "methods_support_median": round(float(np.median([r["expected_accuracy"] for r in neu])), 3),
                   "methods_core_split_median": round(float(np.median([r["core_split"] for r in neu])), 3),
                   "methods_core_split_max": round(float(max(r["core_split"] for r in neu)), 3),
                   "enacted_support_rank": round(float(np.mean([r["expected_accuracy"] < ho[0]["expected_accuracy"]
                                                                 for r in neu])), 3),
                   "enacted_split_rank": round(float(np.mean([r["core_split"] > ho[0]["core_split"] for r in neu])), 3),
                   "stability": {k: v for k, v in o["stability"].items()},
                   "edge_staple_vs_vote_corr": round(float(np.corrcoef(o["edges"]["P"], o["edges"]["vote_cut"])[0, 1]), 3),
                   "seconds": round(o["seconds"])}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", required=True)
    ap.add_argument("--cache", default="/tmp/mapstaple")
    ap.add_argument("--states", nargs="*", default=["PA", "NC", "TX", "WI"])
    ap.add_argument("--only", default="maps,cross,synthetic,national")
    a = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    only = set(a.only.split(","))
    sp = OUT / "summary.json"
    summ = json.loads(sp.read_text()) if sp.exists() else {}
    if "maps" in only:
        for st in a.states:
            o = load_cache(a.cache, st)
            G = Geo(load(st, a.data_root))
            fig_raters(st, o, G)
            fig_cores(st, o, G)
            fig_official(st, o, G)
            if st == "WI":
                fig_analogy(st, o, G)
            print(st, "maps", flush=True)
    if "cross" in only:
        fig_reliability(a.states, a.cache)
        fig_calibration(a.states, a.cache)
        fig_stability(a.states, a.cache)
        summ["featured"] = summary_featured(a.states, a.cache)
    if "synthetic" in only:
        summ["synthetic"] = fig_synthetic()
    if "national" in only and (Path(a.cache) / "national.pkl").exists():
        summ["national"] = fig_national(a.cache)
    sp.write_text(json.dumps(summ, indent=1, default=float))


if __name__ == "__main__":
    main()
