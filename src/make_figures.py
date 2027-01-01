"""Figures for the write-up. Run after alternative_2_with_outside.py."""
import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch
from scipy.signal import fftconvolve

import alternative_2_with_outside as a2
from common import FIGURES, LAND, RESULTS, UTM, national_raster

DARK, ORANGE, RED, GREY, WATER = "#464a52", "#d66014", "#b2182b", "#c4c8ce", "#cfe2f0"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})


def scene(i):
    """All layers of the urban extent for one unit, and its map frame."""
    units, _, country = a2.layers()
    shape, t, box = a2.grid(i)
    x = t.c + (np.arange(shape[1]) + .5) * a2.PIX
    y = t.f - (np.arange(shape[0]) + .5) * a2.PIX
    mx, my = a2.TO_MOLL.transform(*np.meshgrid(x, y))
    land = a2.burn([country.intersection(box)], shape, t)
    water = land & (a2.sample(*national_raster("land_2018", LAND), mx, my) < 5000)
    built = a2.built_from_settlement_map(units.id[i], mx, my) & land
    share = fftconvolve(built.astype(np.float32), a2.KERNEL, "same")
    city = a2.burn([units.geometry[i]], shape, t)
    out, _ = a2.outside_extent(i)
    inside = a2.urban_extent(built, land & ~water, city) & city
    return dict(water=water, built=built, share=share, inside=inside, out=out,
                extent=(t.c, t.c + shape[1] * a2.PIX, t.f - shape[0] * a2.PIX, t.f), geom=units.geometry[i])


def draw(ax, s, layers, frame):
    ax.set_facecolor("white")
    for mask, colour in [(s["water"], WATER)] + layers:
        ax.imshow(np.ma.masked_where(~mask, mask), cmap=ListedColormap([colour]), extent=s["extent"],
                  interpolation="nearest")
    gpd.GeoSeries([s["geom"]], crs=UTM).boundary.plot(ax=ax, color="black", linewidth=1)
    ax.set_xlim(frame[0], frame[2]), ax.set_ylim(frame[1], frame[3])
    ax.set_aspect("equal"), ax.set_xticks([]), ax.set_yticks([]), ax.set_xlabel(""), ax.set_ylabel("")
    km = 2000 if frame[2] - frame[0] < 25000 else 5000
    x0, y0 = frame[0] + (frame[2] - frame[0]) * .04, frame[1] + (frame[3] - frame[1]) * .035
    ax.plot([x0, x0 + km], [y0, y0], color="black", linewidth=2)
    ax.text(x0, y0 + (frame[3] - frame[1]) * .012, f"{km // 1000} km", fontsize=7)


def frame_of(s, pad=.12, with_outside=True):
    b = list(s["geom"].bounds)
    if with_outside and s["out"].any():
        rr, cc = np.nonzero(s["out"])
        x0, _, _, y1 = s["extent"]
        b = [min(b[0], x0 + cc.min() * a2.PIX), min(b[1], y1 - rr.max() * a2.PIX),
             max(b[2], x0 + cc.max() * a2.PIX), max(b[3], y1 - rr.min() * a2.PIX)]
    half = max(b[2] - b[0], b[3] - b[1]) * (1 + pad) / 2
    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    return cx - half, cy - half, cx + half, cy + half


def steps(i):
    s = scene(i)
    f = frame_of(s)
    land = ~s["water"]
    urban = s["built"] & (s["share"] >= .25)
    panels = [
        ("1. Built spaces, 10 m map of 2018", [(s["built"], DARK)], [(DARK, "built")]),
        ("2. Built share of the surrounding 1 km²",
         [((s["share"] >= .25) & land, "#fdcc8a"), ((s["share"] >= .5) & land, "#e37832")],
         [("#fdcc8a", "25-50%"), ("#e37832", "50% or more")]),
        ("3. Built pixels at 25% or more are urban", [(s["built"], GREY), (urban, ORANGE)],
         [(ORANGE, "urban"), (GREY, "rural, left out")]),
        ("4. Open space and nearby clusters added", [(s["inside"], GREY), (s["out"], RED)],
         [(GREY, "urban, inside"), (RED, "urban, outside")]),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(9, 9.8))
    for ax, (title, layers, legend) in zip(axes.flat, panels):
        draw(ax, s, layers, f)
        ax.set_title(title, loc="left", fontsize=10, fontweight="bold")
        ax.legend(handles=[Patch(color=c, label=x) for c, x in legend], loc="upper right", fontsize=8)
    fig.text(.01, .008, "Khulna. Black line: city corporation boundary. Light blue: water. Data: GHSL GHS-BUILT-C and "
                        "GHS-LAND (European Commission, JRC).", fontsize=7.5)
    fig.tight_layout(rect=(0, .02, 1, 1))
    fig.savefig(FIGURES / "urban_extent_steps_khulna.png", dpi=150)


def cities():
    u = pd.read_csv(RESULTS / "alternative_2_units.csv").set_index("id")
    units = a2.layers()[0]
    fig, axes = plt.subplots(3, 4, figsize=(12, 9.9))
    for i, ax in enumerate(axes.flat):
        if i == 11:
            ax.axis("off")
            ax.legend(handles=[Patch(color=GREY, label="urban land, inside the boundary"),
                               Patch(color=RED, label="urban land, outside the boundary"), Patch(color=WATER, label="water"),
                               plt.Line2D([], [], color="black", label="administrative boundary")], loc="center", fontsize=9)
            continue
        s, d = scene(i), u.loc[units.id[i]]
        draw(ax, s, [(s["inside"], GREY), (s["out"], RED)], frame_of(s))
        ax.set_title(f"{d['name']}: {d.lcrpgr_inside:.2f} / {d.lcrpgr:.2f}", loc="left", fontsize=10, fontweight="bold")
    fig.suptitle("LCRPGR 2011-2022, inside the boundary / with the outside urban land. Urban extent of 2018",
                 x=.01, ha="left", fontsize=12)
    fig.text(.01, .008, "Land nearer to another city or paurashava is counted there and not shown. Scales differ. "
                        "Data: GHSL (European Commission, JRC).", fontsize=8)
    fig.tight_layout(rect=(0, .02, 1, .98))
    fig.savefig(FIGURES / "urban_extent_city_corporations.png", dpi=130)


if __name__ == "__main__":
    FIGURES.mkdir(exist_ok=True)
    steps(9)        # C10, Khulna
    cities()
