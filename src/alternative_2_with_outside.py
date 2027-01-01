"""Alternative 2: SDG 11.3.1 for the administrative area plus the adjoining urban land outside it.

1. Urban extent of 2018: GHSL GHS-BUILT-C (10 m) and the density rule of the UN-Habitat training module.
2. Built-up area outside the boundary in 2011 and 2022: GHS-BUILT-S inside that one, fixed extent.
3. Population outside: BBS union population x share of the union's building area that lies in the extent.
4. The indicator for inside + outside.

    python src/alternative_2_with_outside.py
    python src/alternative_2_with_outside.py --built-threshold 0.15   # sensitivity test: other built / not built rule

Needs the BBS/OCHA administrative boundaries in data/admin (see data/README.md).
"""
import argparse
import os
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from functools import lru_cache

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from affine import Affine
from pyproj import Transformer
from rasterio.features import rasterize, shapes
from scipy import ndimage as nd
from scipy.signal import fftconvolve

from alternative_1_inside_boundary import inside_values
from common import (ADMIN, BUILT_C, CACHE, DATA, EPOCHS, LAND, MOLLWEIDE, RESULTS, UTM, built_surface, indicator,
                    national_raster, read_boundaries, read_window, summarise, to_census_years)

PIX = 30                        # m, pixel of the analysis grid (Landsat size, as in the UN-Habitat module)
KM2 = PIX * PIX / 1e6
CIRCLE = 564                    # m, radius of a circle of 1 km2
URBAN = 0.25                    # built-up share of the circle from which a built pixel is urban
FRINGE = 100                    # m, open space this close to urban pixels belongs to the extent
HOLE = 200                      # ha, enclosed open space below this size belongs to the extent
NEIGHBOUR = 15000               # m, other cities this close are considered when land is shared out
WORKERS = min(4, os.cpu_count() or 1)

r = int(np.sqrt(1e6 / np.pi) / PIX) + 1
yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
KERNEL = (np.hypot(xx, yy) * PIX <= CIRCLE).astype(np.float32)
KERNEL /= KERNEL.sum()
TO_MOLL = Transformer.from_crs(UTM, MOLLWEIDE, always_xy=True)


def search_distance(uid):
    """How far outside the boundary the extent is looked for, m."""
    return 20000 if uid[0] == "C" else 10000


@lru_cache
def layers():
    units = read_boundaries()
    country = gpd.read_file(next(ADMIN.glob("*adm0*.shp"))).to_crs(UTM)
    return units, shapely.STRtree(units.geometry.values), country.geometry.make_valid().union_all()


# ---------------------------------------------------------------- step 1, urban extent
def download_settlement_map(i):
    """GHS-BUILT-C around one unit. Classes 11-15 (residential) and 21-25 (other) are built spaces."""
    units = layers()[0]
    uid = units.id[i]
    path = CACHE / "built_c" / f"{uid}.npz"
    if path.exists():
        return
    x1, y1, x2, y2 = units.geometry[i].bounds
    p = search_distance(uid)
    xs, ys = TO_MOLL.transform([x1 - p, x1 - p, x2 + p, x2 + p], [y1 - p, y2 + p, y1 - p, y2 + p])
    a, t = read_window(BUILT_C, (min(xs) - 200, min(ys) - 200, max(xs) + 200, max(ys) + 200))
    built = (a >= 11) & (a <= 25)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp.npz")
    np.savez(tmp, bits=np.packbits(built), shape=built.shape, transform=np.array(tuple(t)[:6]))
    tmp.rename(path)


def built_from_settlement_map(uid, mx, my):
    z = np.load(CACHE / "built_c" / f"{uid}.npz")
    h, w = z["shape"]
    a = np.unpackbits(z["bits"], count=h * w).reshape(h, w) == 1
    t = z["transform"]
    return a[((t[5] - my) / 10).astype(int), ((mx - t[2]) / 10).astype(int)]


def sample(raster, transform, mx, my):
    return raster[((transform.f - my) / 100).astype(int), ((mx - transform.c) / 100).astype(int)]


def urban_extent(built, land, city):
    """Density rule of the UN-Habitat module. All arguments are boolean arrays on the 30 m grid."""
    share = fftconvolve(built.astype(np.float32), KERNEL, "same")
    urban = built & (share >= URBAN)
    ext = (nd.distance_transform_edt(~urban) * PIX <= FRINGE) & land        # fringe open space
    holes, n = nd.label(nd.binary_fill_holes(ext) & ~ext)                   # captured open space
    if n:
        ha = np.bincount(holes.ravel()) * PIX * PIX / 1e4
        ha[0] = np.inf
        ext |= ha[holes] < HOLE
    lab, n = nd.label(ext, np.ones((3, 3)))
    size = np.bincount(lab.ravel(), minlength=n + 1)
    in_city = np.bincount(lab[city], minlength=n + 1)
    in_city[0] = 0
    if not in_city.any():
        return np.zeros_like(ext)
    main = in_city.argmax()                                                 # cluster with most land in the city
    # Inclusion rule: widen each cluster until it has grown by 25%; those that touch the main one belong to it.
    # Main cluster: exact distance. Other clusters: distance for a circle of the same area (sqrt(1.25) - 1 = 0.118).
    gap = nd.distance_transform_edt(lab != main) * PIX
    widen_main = np.sort(gap[lab != main])[int(.25 * size[main])]
    widen = .118 * np.sqrt(size * PIX * PIX / np.pi)
    joined = nd.minimum(gap, lab, np.arange(n + 1)) <= widen_main + widen
    joined[0], joined[main] = False, True
    return joined[lab]


def grid(i):
    """30 m grid around unit i."""
    units = layers()[0]
    p = search_distance(units.id[i])
    x1, y1, x2, y2 = units.geometry[i].bounds
    x1, y1, x2, y2 = x1 - p, y1 - p, x2 + p, y2 + p
    w, h = int((x2 - x1) / PIX), int((y2 - y1) / PIX)
    return (h, w), Affine(PIX, 0, x1, 0, -PIX, y2), shapely.box(x1, y1, x2, y2)


def burn(geoms, shape, transform):
    geoms = [(g, 1) for g in geoms if not g.is_empty]
    if not geoms:
        return np.zeros(shape, bool)
    return rasterize(geoms, out_shape=shape, transform=transform, dtype="uint8") == 1


def outside_extent(i, threshold=None):
    """Urban land that belongs to unit i but lies outside its boundary (boolean array)."""
    units, tree, country = layers()
    shape, t, box = grid(i)
    x, y = np.meshgrid(t.c + (np.arange(shape[1]) + .5) * PIX, t.f - (np.arange(shape[0]) + .5) * PIX)
    mx, my = TO_MOLL.transform(x, y)
    bangladesh = burn([country.intersection(box)], shape, t)
    city = burn([units.geometry[i]], shape, t)
    reach = shapely.box(box.bounds[0] - NEIGHBOUR, box.bounds[1] - NEIGHBOUR,
                        box.bounds[2] + NEIGHBOUR, box.bounds[3] + NEIGHBOUR)
    near = [units.geometry[j] for j in tree.query(reach) if j != i]
    other = burn(near, shape, t) & ~city
    # every piece of land goes to the nearest city or paurashava, so nothing is counted twice
    own = ~other
    if other.any():
        own &= nd.distance_transform_edt(~city) <= nd.distance_transform_edt(~other)
    land = bangladesh & (sample(*national_raster("land_2018", LAND), mx, my) >= 5000)
    if threshold is None:
        built = built_from_settlement_map(units.id[i], mx, my)
    else:
        built = sample(*built_surface(2020), mx, my) / 1e4 >= threshold
    ext = urban_extent(built & bangladesh, land, city) & own
    return ext & ~city, float((ext & city).sum() * KM2)


# ---------------------------------------------------------------- steps 2 and 3, outside the boundary
@lru_cache
def unions():
    """Union grid (100 m), union building area and population outside cities and paurashavas."""
    pop = pd.read_csv(DATA / "union_population_2011_2022.csv", dtype={"union_code": str}).set_index("union_code")
    g = gpd.read_file(next(ADMIN.glob("*adm4*.shp"))).to_crs(UTM)
    g["geometry"] = g.geometry.make_valid()
    g["code"] = g.ADM4_PCODE.str[-6:]
    g = g[g.code.isin(pop.index)].drop_duplicates("code").reset_index(drop=True)
    epochs = {y: built_surface(y) for y in EPOCHS}
    t = epochs[2010][1]
    built = dict(zip((2011, 2022), to_census_years(*(epochs[y][0] / 1e4 for y in EPOCHS))))   # share of the cell
    shape = built[2011].shape
    grid_ = rasterize([(q, k + 1) for k, q in enumerate(g.geometry.to_crs(MOLLWEIDE))], out_shape=shape, transform=t,
                      dtype="int32")
    admin = burn(layers()[0].geometry.to_crs(MOLLWEIDE), shape, t)
    n = len(g) + 1
    # unions that now lie almost completely inside a city or paurashava are dropped;
    # their remaining slivers go to the nearest union that is left
    keep = np.bincount(grid_[~admin], minlength=n) > .3 * np.maximum(np.bincount(grid_.ravel(), minlength=n), 1)
    keep[0] = False
    grid_ = np.where(keep[grid_], grid_, 0)
    ix = nd.distance_transform_edt(grid_ == 0, return_distances=False, return_indices=True)
    nearest = grid_[ix[0], ix[1]]
    free = (grid_ > 0) & ~admin
    total = {y: np.bincount(grid_[free], built[y][free], n)[1:] / 100 for y in built}          # km2 per union
    return g.code.values, pop, nearest, built, total, t


def run(args):
    """Built-up area outside unit i, split by union."""
    i, threshold = args
    units = layers()[0]
    out, inside_km2 = outside_extent(i, threshold)
    uid = units.id[i]
    rows, poly = [], None
    if out.any():
        code, _, nearest, built, total, tm = unions()
        shape, t, _ = grid(i)
        rr, cc = np.nonzero(out)
        mx, my = TO_MOLL.transform(t.c + (cc + .5) * PIX, t.f - (rr + .5) * PIX)
        r1, c1 = ((tm.f - my) / 100).astype(int), ((mx - tm.c) / 100).astype(int)
        k = nearest[r1, c1] - 1
        for u in np.unique(k):
            m = k == u
            rows.append(dict(id=uid, union_code=code[u], urban_land_km2=m.sum() * KM2,
                             **{f"built_{y}_km2": built[y][r1[m], c1[m]].sum() * KM2 for y in built},
                             **{f"union_built_{y}_km2": total[y][u] for y in built}))
        poly = shapely.union_all([shapely.geometry.shape(s) for s, v in
                                  shapes(out.astype("uint8"), mask=out, transform=t) if v])
    return rows, dict(id=uid, urban_inside_km2=inside_km2, urban_outside_km2=out.sum() * KM2, geometry=poly)


def outside_population(parts):
    """Union population x share of the union's building area inside the extent."""
    pop = unions()[1]
    parts = parts.join(pop[["name_2011", "upazila", "zila", "pop2011", "pop2022_used", "method"]], on="union_code")
    for y, p in ((2011, "pop2011"), (2022, "pop2022_used")):
        # a union can never give more than its whole population
        used = parts.groupby("union_code")[f"built_{y}_km2"].transform("sum")
        parts[f"union_built_{y}_km2"] = np.maximum(parts[f"union_built_{y}_km2"], used)
        parts[f"share_{y}"] = (parts[f"built_{y}_km2"] / parts[f"union_built_{y}_km2"]).fillna(0)
        parts[f"outside_pop_{y}"] = parts[p] * parts[f"share_{y}"]
    return parts


# ---------------------------------------------------------------- step 4
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--built-threshold", type=float, metavar="SHARE",
                    help="use GHS-BUILT-S 2020 cells with at least this building share as built (sensitivity test)")
    a = ap.parse_args()
    if not list(ADMIN.glob("*adm4*.shp")) or not list(ADMIN.glob("*adm0*.shp")):
        raise SystemExit("Administrative boundaries (adm0, adm4) not found in data/admin, see data/README.md")
    n = len(layers()[0])
    with ThreadPoolExecutor(6) as ex:                           # fill the cache first
        list(ex.map(built_surface, EPOCHS))
    national_raster("land_2018", LAND)
    if a.built_threshold is None:
        with ThreadPoolExecutor(16) as ex:
            list(ex.map(download_settlement_map, range(n)))
    with ProcessPoolExecutor(WORKERS) as ex:
        done = list(ex.map(run, [(i, a.built_threshold) for i in range(n)], chunksize=4))
    parts = outside_population(pd.DataFrame([x for rows, _ in done for x in rows]))
    extent = gpd.GeoDataFrame([e for _, e in done], crs=UTM)

    u = inside_values().rename(columns=dict(lcr="lcr_inside", pgr="pgr_inside", lcrpgr="lcrpgr_inside"))
    o = parts.assign(fixed=parts.pop2022_used * parts.share_2011).groupby("id")[
        ["built_2011_km2", "built_2022_km2", "outside_pop_2011", "outside_pop_2022", "fixed"]].sum()
    o = o.reindex(u.index).fillna(0)
    u["outside_built_2011_km2"], u["outside_built_2022_km2"] = o.built_2011_km2, o.built_2022_km2
    u["outside_pop_2011"], u["outside_pop_2022"] = o.outside_pop_2011, o.outside_pop_2022
    u["total_built_2011_km2"] = u.built_2011_km2 + o.built_2011_km2
    u["total_built_2022_km2"] = u.built_2022_km2 + o.built_2022_km2
    u["total_pop_2011"], u["total_pop_2022"] = u.pop2011 + o.outside_pop_2011, u.pop2022 + o.outside_pop_2022
    u["lcr"], u["pgr"], u["lcrpgr"] = indicator(u.total_built_2011_km2, u.total_built_2022_km2,
                                                u.total_pop_2011, u.total_pop_2022)
    e = extent.set_index("id")
    u["urban_inside_km2"], u["urban_outside_km2"] = e.urban_inside_km2, e.urban_outside_km2
    s = summarise(u, "total_built_2011_km2", "total_built_2022_km2", "total_pop_2011", "total_pop_2022")
    s.insert(2, "lcrpgr_inside", summarise(u, "built_2011_km2", "built_2022_km2", "pop2011", "pop2022").lcrpgr)
    # sensitivity of the outside population: (a) 2011 union shares kept, (b) density of the area inside the boundary
    u["p22_a"] = u.pop2022 + o.fixed
    u["p11_b"] = u.pop2011 + o.built_2011_km2 * u.pop2011 / u.built_2011_km2
    u["p22_b"] = u.pop2022 + o.built_2022_km2 * u.pop2022 / u.built_2022_km2
    total = ("total_built_2011_km2", "total_built_2022_km2")
    s["lcrpgr_share_2011_kept"] = summarise(u, *total, "total_pop_2011", "p22_a").lcrpgr
    s["lcrpgr_inside_density"] = summarise(u, *total, "p11_b", "p22_b").lcrpgr

    RESULTS.mkdir(exist_ok=True)
    tag = "" if a.built_threshold is None else f"_built_{a.built_threshold:g}"
    drop = ["p22_a", "p11_b", "p22_b", "boundary_source", "boundary_source_url"]
    u.drop(columns=drop).round(6).to_csv(RESULTS / f"alternative_2_units{tag}.csv")
    s.round(6).to_csv(RESULTS / f"alternative_2_summary{tag}.csv", index=False)
    if not tag:
        parts.round(6).to_csv(RESULTS / "alternative_2_outside_population_by_union.csv", index=False)
        extent[extent.geometry.notna()].to_file(RESULTS / "urban_extent_2018_outside.gpkg", driver="GPKG", layer="outside")
    print(s[["group", "units", "lcrpgr_inside", "lcr", "pgr", "lcrpgr", "lcrpgr_share_2011_kept",
             "lcrpgr_inside_density"]].round(4).to_string(index=False))


if __name__ == "__main__":
    main()
