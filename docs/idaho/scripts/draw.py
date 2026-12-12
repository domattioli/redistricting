"""Map pictures for the Idaho explainer (block-group Voronoi cells clipped to the state outline)."""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import shapely
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from scipy.spatial import Voronoi
from shapely.geometry import MultiPolygon, Point, Polygon

from redistricting_addons.ensemble import ROOT

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
raw = json.loads((ROOT / "site" / "data" / "ID.json").read_text(encoding="utf-8"))
x, y = np.asarray(raw["x"]), np.asarray(raw["y"])
n = len(x)
cty = np.asarray(raw["cty"])
outline = shapely.union_all([Polygon(p[0], p[1:]) for p in raw["outline"]]).buffer(0)
S = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))
NAMES = {"recom": "Plain", "counties": "Counties", "towns": "Towns", "schools": "School districts",
         "zip": "Zip codes", "watersheds": "Watersheds", "nature": "Natural features"}
ORDER = ["recom", "counties", "towns", "schools", "zip", "watersheds", "nature"]

# real block-group shapes (Census 2020 cartographic boundary file), lon/lat scaled by cos(44.5 deg)
from redistricting_addons import cenpop, graphs
COS = np.cos(np.radians(44.5))
rows = cenpop.rows("16")
x = np.array([float(r[6]) for r in rows]) * COS
y = np.array([float(r[5]) for r in rows])
shp, shx, dbf_p = graphs.boundary_files()
dbf = graphs.read_dbf(dbf_p, ["STATEFP", "GEOID"])
index = {r[0] + r[1] + r[2] + r[3]: i for i, r in enumerate(rows)}
recs = np.flatnonzero(dbf["STATEFP"] == "16")
rec_unit = {int(r): index[dbf["GEOID"][r]] for r in recs if dbf["GEOID"][r] in index}
polys = graphs.read_polygons(shp, shx, list(rec_unit))
cells = np.empty(n, dtype=object)
for rec, rings in polys.items():
    parts = [Polygon(np.c_[rg[:, 0] * COS, rg[:, 1]]).buffer(0) for rg in rings]
    cells[rec_unit[rec]] = shapely.union_all(parts)
for i in range(n):
    if cells[i] is None:
        cells[i] = Point(x[i], y[i]).buffer(0.005)
outline = shapely.union_all(cells.tolist()).buffer(0.002).buffer(-0.002)
county_lines = [shapely.union_all(cells[cty == c].tolist()).boundary for c in range(cty.max() + 1)]
d24, r24 = np.load(OUT / "d24.npy"), np.load(OUT / "r24.npy")
d26, r26 = np.load(OUT / "d26.npy"), np.load(OUT / "r26.npy")
POP = np.asarray(raw["pop"], float)
RB = LinearSegmentedColormap.from_list("rb", ["#b2182b", "#ef8a62", "#fddbc7", "#f7f7f7", "#d1e5f0", "#67a9cf", "#2166ac"])
NORM = TwoSlopeNorm(vmin=0.1, vcenter=0.5, vmax=0.9)
TWO = ["#8fb9a8", "#f2c879"]
# Treasure Valley (Boise area) inset window, from Ada county units
ada = cty == [c["name"] for c in raw["counties"]].index("Ada")
canyon = cty == [c["name"] for c in raw["counties"]].index("Canyon")
tv = ada | canyon
CITIES = {}
bx = (-116.85 * COS, -115.98 * COS, 43.38, 43.80)


def _city(county, top=0.15):
    ci = [c["name"] for c in raw["counties"]].index(county)
    idx = np.where(cty == ci)[0]
    dens = POP[idx] / np.array([max(cells[i].area, 1e-6) for i in idx])
    sel = idx[dens >= np.quantile(dens, 1 - top)]
    return float(np.average(x[sel], weights=POP[sel])), float(np.average(y[sel], weights=POP[sel]))


def draw_geom(ax, geom, **kw):
    geoms = geom.geoms if hasattr(geom, "geoms") else [geom]
    for gm in geoms:
        if gm.is_empty:
            continue
        if gm.geom_type == "Polygon":
            ax.fill(*gm.exterior.xy, **kw)
        elif gm.geom_type in ("LineString", "LinearRing"):
            ax.plot(*gm.xy, **kw)
        elif gm.geom_type.startswith("Multi") or gm.geom_type == "GeometryCollection":
            draw_geom(ax, gm, **kw)

LL = {"Boise": (43.615, -116.202), "Nampa": (43.540, -116.563), "Meridian": (43.612, -116.391),
      "Caldwell": (43.663, -116.687), "Coeur d'Alene": (47.678, -116.780), "Moscow": (46.732, -117.000),
      "Lewiston": (46.417, -117.017), "Idaho Falls": (43.492, -112.034), "Pocatello": (42.871, -112.446),
      "Twin Falls": (42.563, -114.461), "Ketchum": (43.680, -114.364)}
CITIES.update({k: (lo * COS, la) for k, (la, lo) in LL.items()})


def districts(lab):
    return {d: shapely.union_all(cells[lab == d].tolist()) for d in np.unique(lab)}


def panel(ax, lab, title, mode, k, box=None, sub=None, counties=False):
    dd = districts(lab)
    for d, geom in dd.items():
        m = lab == d
        if mode == "two":
            col = TWO[d % 2]
        else:
            dsum, rsum = (d24, r24) if mode == "lean24" else (d26, r26)
            col = RB(NORM(dsum[m].sum() / (dsum[m].sum() + rsum[m].sum())))
        for i in np.where(m)[0]:  # cell by cell, so districts with holes draw right
            if box and not (box[0] - 0.1 <= x[i] <= box[1] + 0.1 and box[2] - 0.1 <= y[i] <= box[3] + 0.1):
                continue
            draw_geom(ax, cells[i], color=col, lw=0.2, ec=col)
    if counties:
        for cl in county_lines:
            draw_geom(ax, cl, color="#999999", lw=0.3)
    for geom in dd.values():
        draw_geom(ax, geom.boundary, color="#222222", lw=0.9 if k > 2 else 1.4)
    draw_geom(ax, outline.boundary, color="#222222", lw=1.0)
    for nm, (cx, cy) in CITIES.items():
        if box and not (box[0] <= cx <= box[1] and box[2] <= cy <= box[3]):
            continue
        if box is None and nm in ("Nampa", "Meridian", "Caldwell"):
            continue
        ax.plot(cx, cy, "o", ms=2.5, color="#222222")
        ax.text(cx + (0.04 if box is None else 0.006), cy + (0.04 if box is None else 0.006), nm, fontsize=6.5 if box is None else 8, color="#222222")
    if mode == "two":
        parts = []
        for d in sorted(dd):
            m = lab == d
            sh24 = d24[m].sum() / (d24[m].sum() + r24[m].sum())
            sh26 = d26[m].sum() / (d26[m].sum() + r26[m].sum())
            parts.append(f"{'Green' if d % 2 == 0 else 'Gold'}: {sh24:.0%} Dem (2024), {sh26:.0%} Dem (2026)")
        sub = "\n".join(parts)
    ax.set_aspect("equal")
    if box:
        ax.set_xlim(box[0], box[1]); ax.set_ylim(box[2], box[3])
    ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title(title, fontsize=10, pad=3)
    if sub:
        ax.text(0.5, -0.02, sub, transform=ax.transAxes, ha="center", va="top", fontsize=8, color="#444444")


def seats(lab, dsum, rsum, k):
    D = np.bincount(lab, weights=dsum, minlength=k); R = np.bincount(lab, weights=rsum, minlength=k)
    return int((D > R).sum())


def grid_of(chamber, k, mode, fname, which=0, with_cons=True, box=None, title=None):
    labs = [(NAMES[s], np.load(OUT / f"{chamber}.{s}.npy")[which]) for s in ORDER]
    extra = []
    if with_cons and (OUT / f"{chamber}.consensus.npy").exists():
        extra.append(("Consensus (STAPLE)", np.load(OUT / f"{chamber}.consensus.npy")))
    extra.append(("Map in use today", np.load(OUT / f"{chamber}.official.npy")))
    allp = labs + extra
    cols = 3
    rows = int(np.ceil(len(allp) / cols))
    fig, axs = plt.subplots(rows, cols, figsize=(3.3 * cols, 3.9 * rows) if not box else (3.6 * cols, 3.0 * rows))
    for ax, (t, lab) in zip(axs.flat, allp):
        sub = None
        if mode != "two":
            sub = f"Dem-leaning: {seats(lab, d24, r24, k)} (2024 pres) · {seats(lab, d26, r26, k)} (2026 gov)"
        panel(ax, lab, t, mode, k, box=box, sub=sub)
    for ax in list(axs.flat)[len(allp):]:
        ax.axis("off")
    if title:
        fig.suptitle(title, fontsize=12, y=0.995)
    fig.tight_layout()
    fig.savefig(OUT / fname, dpi=130)
    plt.close(fig)


def agree_map(chamber, k, fname, box=None):
    lab = np.load(OUT / f"{chamber}.consensus.npy")
    ag = np.load(OUT / f"{chamber}.agree.npy")
    fig, axs = plt.subplots(1, 2 if box else 1, figsize=(10, 5.6) if box else (5.2, 6.2))
    axs = np.atleast_1d(axs)
    cm = LinearSegmentedColormap.from_list("ag", ["#d95f02", "#fdd49e", "#ffffff"])
    for j, ax in enumerate(axs):
        for i in range(n):
            if box and j == 1 and not (bx[0] <= x[i] <= bx[1] and bx[2] <= y[i] <= bx[3]):
                continue
            draw_geom(ax, cells[i], color=cm(min(1, max(0, (ag[i] - 0.3) / 0.7))), lw=0)
        for geom in districts(lab).values():
            draw_geom(ax, geom.boundary, color="#222222", lw=0.9)
        draw_geom(ax, outline.boundary, color="#222222", lw=1.0)
        ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
        for s in ax.spines.values():
            s.set_visible(False)
        if box and j == 1:
            ax.set_xlim(bx[0], bx[1]); ax.set_ylim(bx[2], bx[3]); ax.set_title("Boise area", fontsize=10)
        elif box:
            ax.set_title("Whole state", fontsize=10)
    sm = plt.cm.ScalarMappable(cmap=cm, norm=plt.Normalize(30, 100))
    cb = fig.colorbar(sm, ax=list(axs), orientation="horizontal", fraction=0.04, pad=0.03)
    cb.set_label("Share of neutral maps that put this neighborhood in the consensus district (%)", fontsize=8)
    fig.savefig(OUT / fname, dpi=130, bbox_inches="tight")
    plt.close(fig)


def legend_strip(fname):
    fig, ax = plt.subplots(figsize=(6, 0.7))
    sm = plt.cm.ScalarMappable(cmap=RB, norm=NORM)
    cb = fig.colorbar(sm, cax=ax, orientation="horizontal")
    cb.set_ticks([0.1, 0.3, 0.5, 0.7, 0.9]); cb.set_ticklabels(["10% D", "30% D", "50/50", "70% D", "90% D"])
    cb.set_label("Democratic share of the two-party vote in the district", fontsize=8)
    fig.savefig(OUT / fname, dpi=130, bbox_inches="tight"); plt.close(fig)


if __name__ == "__main__":
    what = sys.argv[1:] or ["congress", "senate"]
    if "congress" in what:
        grid_of("congress", 2, "two", "congress_maps.png",
                title="Idaho Congress: one typical map from each neutral version, the consensus, and the map in use")
        agree_map("congress", 2, "congress_agree.png")
    if "senate" in what:
        legend_strip("lean_legend.png")
        grid_of("senate", 35, "lean24", "senate_maps.png",
                title="Idaho Senate: typical neutral maps, colored by 2024 presidential vote")
        grid_of("senate", 35, "lean24", "senate_maps_boise.png", box=bx,
                title="Boise area close-up (Ada and Canyon counties), 2024 presidential vote")
        if (OUT / "senate.consensus.npy").exists():
            agree_map("senate", 35, "senate_agree.png", box=True)
    print("ok")
