"""Numbers and pictures for the hypothetical 3-district Idaho (2026-12-08). Run after cd3.py."""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import draw as D  # noqa: E402
from redistricting_addons import batch  # noqa: E402
from redistricting_addons.consensus import SCHEMES, align  # noqa: E402

HERE = Path(__file__).resolve().parent
C3 = HERE / "cd3"
OUT = D.OUT
K = 3
ORDER, NAMES = D.ORDER, D.NAMES
COLS = ["#8fb9a8", "#f2c879", "#b8a4d6"]
pop = D.POP


def lean(lab):
    out = {}
    for e, (d, r) in {"pres2024": (D.d24, D.r24), "gov2026": (D.d26, D.r26)}.items():
        Dv = np.bincount(lab, weights=d, minlength=K); Rv = np.bincount(lab, weights=r, minlength=K)
        sh = Dv / (Dv + Rv)
        out[e] = {"seats_d": int((sh > 0.5).sum()), "shares": [round(float(s), 4) for s in sh]}
    return out


cons = json.loads((C3 / "consensus" / "ID.staple.census.json").read_text(encoding="utf-8"))
ref = np.asarray(cons["labels"])
res = {"schemes": {}, "consensus": {k: cons[k] for k in ("agree_mean_pop", "max_dev_pct", "repair_changed_pop_pct")}}
res["consensus"]["lean"] = lean(ref)
labs = {}
for s in ORDER:
    suf = SCHEMES[s]
    ens = json.loads((C3 / "ensembles" / f"ID{suf}.json").read_text(encoding="utf-8"))
    mp = json.loads((C3 / "ensembles" / "maps" / f"ID{suf}.json").read_text(encoding="utf-8"))
    ok, tv, sh = batch.check(ens, 0.10, 0.01)
    maps = [align(np.asarray(m), ref, pop, K) for m in [mp["typical"], *mp["final"]]]
    labs[s] = maps
    res["schemes"][s] = {"name": NAMES[s], "settled": ok, "seats_tv": tv, "share_diff": sh, "samples": ens["samples"],
                         "hist": {e: ens["elections"][e]["seats_d_histogram"] for e in ("pres2016", "pres2020", "pres2024")},
                         "q24": ens["elections"]["pres2024"]["sorted_d_share_quantiles"],
                         "county_splits_median": ens["county_splits"]["quantiles"][2],
                         "maps": [lean(m) for m in maps],
                         "same_as_consensus": [round(float(pop[m == ref].sum() / pop.sum()), 3) for m in maps]}
(OUT / "cd3_summary.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
for s, v in res["schemes"].items():
    print(v["name"], v["settled"], v["seats_tv"], v["share_diff"], v["hist"]["pres2024"],
          [m["pres2024"]["shares"] for m in v["maps"]], [m["gov2026"]["seats_d"] for m in v["maps"]])
print("consensus", res["consensus"])


def panel(ax, lab, title):
    dd = D.districts(lab)
    for d in dd:
        for i in np.where(lab == d)[0]:
            D.draw_geom(ax, D.cells[i], color=COLS[d], lw=0.2, ec=COLS[d])
    for geom in dd.values():
        D.draw_geom(ax, geom.boundary, color="#222222", lw=1.3)
    D.draw_geom(ax, D.outline.boundary, color="#222222", lw=1.0)
    for nm, (cx, cy) in D.CITIES.items():
        if nm in ("Nampa", "Meridian", "Caldwell"):
            continue
        ax.plot(cx, cy, "o", ms=2.5, color="#222222")
        ax.text(cx + 0.04, cy + 0.04, nm, fontsize=6.5, color="#222222")
    L = lean(lab)
    sub = "\n".join(f"{['Green', 'Gold', 'Purple'][d]}: {L['pres2024']['shares'][d]:.0%} Dem (2024), "
                    f"{L['gov2026']['shares'][d]:.0%} (2026)" for d in range(K))
    ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.set_title(title, fontsize=10, pad=3)
    ax.text(0.5, -0.02, sub, transform=ax.transAxes, ha="center", va="top", fontsize=7.5, color="#444444")


fig, axs = plt.subplots(3, 3, figsize=(10, 12.6))
allp = [(NAMES[s], labs[s][0]) for s in ORDER] + [("Consensus (STAPLE)", ref)]
for ax, (t, lab) in zip(axs.flat, allp):
    panel(ax, lab, t)
for ax in list(axs.flat)[len(allp):]:
    ax.axis("off")
fig.suptitle("Idaho with three congressional districts: typical map per variant and the consensus", fontsize=12, y=0.995)
fig.tight_layout()
fig.savefig(OUT / "cd3_maps.png", dpi=130); plt.close(fig)

# consensus + Boise close-up + agreement
ag = np.asarray(cons["agree"])
fig, axs = plt.subplots(1, 3, figsize=(13, 5.6))
panel(axs[0], ref, "Consensus map")
for j, ax in enumerate(axs[1:]):
    for i in range(D.n):
        if j == 0 and not (D.bx[0] - 0.1 <= D.x[i] <= D.bx[1] + 0.1 and D.bx[2] - 0.1 <= D.y[i] <= D.bx[3] + 0.1):
            continue
        col = COLS[ref[i]] if j == 0 else plt.get_cmap("Oranges_r")(0.15 + 0.85 * min(1, max(0, (ag[i] - 0.3) / 0.7)))
        D.draw_geom(ax, D.cells[i], color=col, lw=0.2, ec=col)
    for geom in D.districts(ref).values():
        D.draw_geom(ax, geom.boundary, color="#222222", lw=1.3)
    D.draw_geom(ax, D.outline.boundary, color="#222222", lw=1.0)
    ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(False)
    if j == 0:
        ax.set_xlim(D.bx[0], D.bx[1]); ax.set_ylim(D.bx[2], D.bx[3]); ax.set_title("Boise area", fontsize=10)
        for nm in ("Boise", "Meridian", "Nampa", "Caldwell"):
            cx, cy = D.CITIES[nm]; ax.plot(cx, cy, "o", ms=3, color="#222222"); ax.text(cx + 0.006, cy + 0.006, nm, fontsize=8)
    else:
        ax.set_title("Agreement (white = all neutral maps agree)", fontsize=10)
fig.tight_layout()
fig.savefig(OUT / "cd3_consensus.png", dpi=130, bbox_inches="tight"); plt.close(fig)
print("ok")
