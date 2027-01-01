"""Alternative 1 (main value): SDG 11.3.1 inside the administrative boundary.

built-up area : GHSL GHS-BUILT-S R2023A, inside each boundary
population    : BBS census 2011 and 2022, inside the same boundary

    python src/alternative_1_inside_boundary.py            # built-up areas from data/ghsl_built_up_by_unit.csv
    python src/alternative_1_inside_boundary.py --measure  # measure them again from the original JRC files
"""
import argparse

import numpy as np
import pandas as pd
from affine import Affine
from rasterio.features import rasterize

from common import (DATA, EPOCHS, MOLLWEIDE, RESULTS, built_surface, indicator, read_boundaries, read_units,
                    summarise, to_census_years)

SUB = 10    # each 100 m cell is split in 10 x 10 parts to weight cells cut by the boundary


def measure():
    """Sum the building footprint inside each boundary; a cut cell counts with its share inside."""
    g = read_boundaries(MOLLWEIDE)
    raster = {y: built_surface(y) for y in EPOCHS}
    t = raster[EPOCHS[0]][1]
    rows = []
    for uid, q in zip(g.id, g.geometry):
        x1, y1, x2, y2 = q.bounds
        c0, c1 = int((x1 - t.c) // 100), int((x2 - t.c) // 100) + 1
        r0, r1 = int((t.f - y2) // 100), int((t.f - y1) // 100) + 1
        h, w = r1 - r0, c1 - c0
        fine = Affine(100 / SUB, 0, t.c + c0 * 100, 0, -100 / SUB, t.f - r0 * 100)
        m = rasterize([(q, 1)], out_shape=(h * SUB, w * SUB), transform=fine, dtype="uint8")
        share = m.reshape(h, SUB, w, SUB).mean((1, 3))
        rows.append({"id": uid, **{f"built_m2_{y}": (raster[y][0][r0:r1, c0:c1] * share).sum() for y in EPOCHS}})
    return pd.DataFrame(rows).set_index("id")


def inside_values(built=None):
    """One row per unit, with the inputs and the indicator inside the boundary."""
    u = read_units()
    if built is None:
        built = pd.read_csv(DATA / "ghsl_built_up_by_unit.csv").set_index("id")
    b = built.reindex(u.index)
    v1, v2 = to_census_years(*(b[f"built_m2_{y}"] / 1e6 for y in EPOCHS))
    u["built_2011_km2"], u["built_2022_km2"] = v1, v2
    u["lcr"], u["pgr"], u["lcrpgr"] = indicator(v1, v2, u.pop2011, u.pop2022)
    return u


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--measure", action="store_true", help="measure built-up area again from the JRC rasters")
    a = ap.parse_args()
    built = None
    if a.measure:
        built = measure()
        ref = pd.read_csv(DATA / "ghsl_built_up_by_unit.csv").set_index("id")[built.columns]
        d = (built / ref - 1).abs() * 100
        print(f"JRC files against the stored Earth Engine values: largest difference {np.nanmax(d.values):.2f}%, "
              f"total {abs(built.values.sum() / ref.values.sum() - 1) * 100:.3f}%")
    u = inside_values(built)
    s = summarise(u, "built_2011_km2", "built_2022_km2", "pop2011", "pop2022")
    RESULTS.mkdir(exist_ok=True)
    tag = "_measured" if a.measure else ""
    cols = ["type", "name", "district", "division", "group", "pop2011", "pop2022", "built_2011_km2",
            "built_2022_km2", "lcr", "pgr", "lcrpgr", "note"]
    u[cols].round(6).to_csv(RESULTS / f"alternative_1_units{tag}.csv")
    s.round(6).to_csv(RESULTS / f"alternative_1_summary{tag}.csv", index=False)
    print(s[["group", "units", "lcr", "pgr", "lcrpgr"]].round(4).to_string(index=False))


if __name__ == "__main__":
    main()
