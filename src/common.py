"""Shared inputs and formulas for both alternatives of SDG indicator 11.3.1."""
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.windows import from_bounds

ROOT = Path(__file__).resolve().parent.parent
DATA, RESULTS, FIGURES = ROOT / "data", ROOT / "results", ROOT / "figures"
CACHE = DATA / "cache"          # GHSL downloads, not committed
ADMIN = DATA / "admin"          # BBS/OCHA administrative boundaries, not committed

YEARS = 2022 - 2011             # t in the formulas
EPOCHS = (2010, 2015, 2020, 2025)
UTM = "EPSG:32646"              # metres, for distances and areas
MOLLWEIDE = "ESRI:54009"        # grid of the GHSL rasters

GHSL = "/vsicurl/https://jrc-ghsl.s3.eu-central-1.amazonaws.com/"
BUILT_S = GHSL + "ghs-built-s/r2023a/54009/100m/{y}/GHS_BUILT_S_E{y}_GLOBE_R2023A_54009_100_V1_0.tif"
LAND = GHSL + "ghs-land/r2022a/54009/100m/2018/GHS_LAND_E2018_GLOBE_R2022A_54009_100_V1_0.tif"
BUILT_C = GHSL + ("ghs-built-c-msz/r2023a/54009/10m/2018/"
                  "GHS_BUILT_C_MSZ_E2018_GLOBE_R2023A_54009_10_V1_0.tif")
GDAL_OPTIONS = dict(
    GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
    GDAL_HTTP_MULTIPLEX="YES",
    GDAL_HTTP_MERGE_CONSECUTIVE_RANGES="YES",
    CPL_VSIL_CURL_CHUNK_SIZE=1048576,
)

DIVISIONS = ["Barisal", "Chittagong", "Dhaka", "Khulna", "Mymensingh", "Rajshahi", "Rangpur", "Sylhet"]


# ---------------------------------------------------------------- inputs
def read_units():
    """337 units: 11 city areas (C01-C11) and 326 paurashavas (P001-P326)."""
    return pd.read_csv(DATA / "units.csv").set_index("id")


def read_boundaries(crs=UTM):
    g = gpd.read_file(DATA / "boundaries.gpkg").to_crs(crs)
    g["geometry"] = g.geometry.make_valid()
    return g


def read_window(url, bounds):
    """Read only the part of a remote GeoTIFF inside `bounds` (in the CRS of the raster)."""
    with rasterio.Env(**GDAL_OPTIONS), rasterio.open(url) as src:
        w = from_bounds(*bounds, src.transform).round_offsets().round_lengths()
        return src.read(1, window=w), src.window_transform(w)


def national_raster(name, url):
    """100 m GHSL raster cut to the study area plus 15 km. Downloaded once, then read from the cache."""
    path = CACHE / f"{name}.tif"
    if not path.exists():
        x1, y1, x2, y2 = gpd.read_file(DATA / "boundaries.gpkg").to_crs(MOLLWEIDE).total_bounds
        k, pad = 1000, 15000
        box = (np.floor(x1 / k) * k - pad, np.floor(y1 / k) * k - pad,
               np.ceil(x2 / k) * k + pad, np.ceil(y2 / k) * k + pad)
        a, t = read_window(url, box)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        with rasterio.open(tmp, "w", driver="GTiff", width=a.shape[1], height=a.shape[0], count=1,
                           dtype=a.dtype, crs=MOLLWEIDE, transform=t, compress="deflate") as dst:
            dst.write(a, 1)
        tmp.rename(path)
    with rasterio.open(path) as src:
        a, t = src.read(1), src.transform
    return np.where(a > 10000, 0, a), t         # values above 10,000 m2 per cell are "no data"


def built_surface(year):
    """Building footprint, m2 per 100 m cell."""
    return national_raster(f"built_s_{year}", BUILT_S.format(y=year))


# ---------------------------------------------------------------- formulas
def to_census_years(b2010, b2015, b2020, b2025):
    """Linear interpolation from the GHSL epochs to the census years 2011 and 2022."""
    return b2010 + (b2015 - b2010) / 5, b2020 + (b2025 - b2020) * 2 / 5


def indicator(v1, v2, p1, p2, years=YEARS):
    """UN metadata, 11.3.1. v: built-up area, p: population, 1: start, 2: end."""
    v1, v2, p1, p2 = (np.asarray(x, dtype=float) for x in (v1, v2, p1, p2))
    with np.errstate(divide="ignore", invalid="ignore"):
        lcr = (v2 - v1) / v1 / years
        pgr = np.log(p2 / p1) / years
        return lcr, pgr, lcr / pgr


def groups(units):
    """Reporting groups. Totals use the core group only."""
    core = units.group == "core"
    city, paura = units.type == "city_corporation", units.type == "paurashava"
    out = {
        "City corporations": city & core,
        "Paurashavas, core": paura & core,
        "Combined": core,
        "Paurashavas, core + supplementary": paura & (units.group != "no_2011_population"),
    }
    for d in DIVISIONS:
        out[f"Paurashavas, {d} division"] = paura & core & (units.division == d)
    return out


def summarise(units, v1, v2, p1, p2):
    """Group values: add up areas and people first, then calculate the ratio once (not a mean of ratios)."""
    rows = []
    for name, m in groups(units).items():
        a = [units.loc[m, c].sum() for c in (v1, v2, p1, p2)]
        lcr, pgr, ratio = indicator(*a)
        rows.append(dict(group=name, units=int(m.sum()), built_2011_km2=a[0], built_2022_km2=a[1],
                         pop_2011=a[2], pop_2022=a[3], lcr=float(lcr), pgr=float(pgr), lcrpgr=float(ratio),
                         built_per_person_2011_m2=a[0] * 1e6 / a[2], built_per_person_2022_m2=a[1] * 1e6 / a[3],
                         built_change=a[1] / a[0] - 1))
    return pd.DataFrame(rows)
