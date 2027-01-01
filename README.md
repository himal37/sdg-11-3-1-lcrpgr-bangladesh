# SDG indicator 11.3.1 for Bangladesh, 2011-2022

Ratio of land consumption rate to population growth rate (LCRPGR) for all city corporations and paurashavas of
Bangladesh, from open satellite data (GHSL) and the BBS censuses of 2011 and 2022.

The indicator is calculated in two ways:

| | Alternative 1 (main value) | Alternative 2 |
|---|---|---|
| Area | inside the administrative boundary | the same area plus the adjoining urban land outside it |
| Built-up area | GHSL GHS-BUILT-S | GHSL GHS-BUILT-S |
| Population | census | census, plus an estimate for the land outside |
| Code | `src/alternative_1_inside_boundary.py` | `src/alternative_2_with_outside.py` |

## Results

| LCRPGR 2011-2022 | Units | Alternative 1 | Alternative 2 |
|---|---:|---:|---:|
| City corporations | 11 | 0.32 | 0.31 |
| Paurashavas | 273 | 0.63 | 0.59 |
| **Combined** | **284** | **0.48** | **0.46** |

Built-up area grew at about half the rate of the population, so these towns and cities became denser. Counting the urban
land outside the boundaries does not change that.

The 11 city areas cover 12 city corporations; Dhaka North and South are treated as one. 53 of the 326 paurashavas are
not in the totals ([why](METHODOLOGY.md#34-which-units-are-in-the-totals)).

**[METHODOLOGY.md](METHODOLOGY.md)** has the full write-up: data, formulas, every step of both alternatives, results,
checks and limitations.

![Urban extent of the city corporations](figures/urban_extent_city_corporations.png)

## Run it

Python 3.11 or newer.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python src/alternative_1_inside_boundary.py     # seconds, works offline
python src/scenarios_2030.py                    # possible values for 2030

# needs two shapefiles in data/admin (see data/README.md) and an internet connection
python src/alternative_2_with_outside.py        # about 2 minutes with 4 processes and a fast connection
python src/make_figures.py

python src/check_results.py                     # compares the results with the published values
```

Options:

- `alternative_1_inside_boundary.py --measure` measures the built-up areas again from the original JRC files. The
  stored values come from Google Earth Engine (`gee/ghsl_built_up_by_unit.js`).
- `alternative_2_with_outside.py --built-threshold 0.15` repeats alternative 2 with another rule for "built" (sensitivity test).

## Folders

```
data/       inputs, and data/README.md with sources and downloads
gee/        Google Earth Engine script for the built-up area inside each boundary
src/        code
results/    output tables, and the urban land outside each boundary (GeoPackage)
figures/    maps
```

Main output files:

| File | Content |
|---|---|
| `results/alternative_1_summary.csv`, `alternative_2_summary.csv` | groups and divisions |
| `results/alternative_1_units.csv`, `alternative_2_units.csv` | every city and paurashava |
| `results/alternative_2_outside_population_by_union.csv` | how the population outside was estimated, union by union |
| `results/urban_extent_2018_outside.gpkg` | urban land outside each boundary |
| `results/scenarios_2030.csv` | four scenarios for 2022-2030 |
| `results/workbooks/sdg_11_3_1_final_ghsl_bbs.xlsx` | alternative 1 in Excel with live formulas, in Bangla |
| `results/workbooks/sdg_11_3_1_full_two_values.xlsx` | both alternatives in Excel with live formulas, in Bangla |

In the tables `lcr` and `pgr` are yearly rates as fractions (0.0063 = 0.63%).

## Data and terms

GHSL is produced by the European Commission, Joint Research Centre. Census data are from the Bangladesh Bureau of
Statistics. Four boundaries come from OpenStreetMap (© OpenStreetMap contributors, ODbL). See
[data/README.md](data/README.md) before you reuse the data.
