# Data

## In this repository

| File | Content | Source |
|---|---|---|
| `units.csv` | 337 units: 11 city areas (`C01`-`C11`, Dhaka North and South as one) and 326 paurashavas (`P001`-`P326`), group, census population 2011 and 2022, notes, source of each boundary | BBS |
| `boundaries.gpkg` | Boundary of each unit, WGS 84, layer `units` | see `boundary_source` in `units.csv` |
| `ghsl_built_up_by_unit.csv` | Building footprint inside each boundary, m², 2010, 2015, 2020, 2025, 2030 | GHSL GHS-BUILT-S R2023A. 2010-2025 from `gee/ghsl_built_up_by_unit.js`, 2030 from the original JRC file. 2025 and 2030 are GHSL projections |
| `union_population_2011_2022.csv` | Population of 4,553 unions, matched between the two censuses | BBS Union Statistics 2011 and 2022, Table U01, built by `src/prepare_union_population.py` |
| `enlarged_city_population_2011.csv` | The 2011 areas that were added up for the six cities formed or enlarged after 2011 | BBS |

`group` in `units.csv`: `core` is in the totals, `supplementary` and `no_2011_population` are not (see METHODOLOGY.md, section 3.4).

`method` in the union file: `census` means the 2022 census figure is used. The two `upazila_growth_...` values mean the
2022 figure is an estimate: the 2011 population times the median growth of the unions in the same upazila.

## To download yourself

Not included because of their size or because they belong to others.

1. **Administrative boundaries, for alternative 2 only.** Bangladesh subnational administrative boundaries, BBS edition of
   13 November 2020, published by OCHA on HDX: <https://data.humdata.org/dataset/cod-ab-bgd>. Put these shapefiles
   (`.shp`, `.shx`, `.dbf`, `.prj`) in `data/admin/`:
   - `bgd_admbnda_adm0_bbs_20201113`
   - `bgd_admbnda_adm4_bbs_20201113`

   HDX may show a newer edition. The union codes in this repository are the last six digits of `ADM4_PCODE` in the 2020 edition.
2. **BBS PDF tables, only to rebuild the union file.** Save them in `data/bbs_pdf/` under the names given in
   `src/prepare_union_population.py`.
   - Census 2011: <https://bbs.gov.bd/pages/static-pages/6922dc4e933eb65569e0f9dc>
   - Census 2022: <https://bbs.gov.bd/pages/static-pages/6922e073933eb65569e27220>

GHSL rasters are read from the public JRC bucket on AWS and stored in `data/cache/` (about 0.5 GB). No account is needed.

## Terms of use

Check these before you reuse the data.

- GHSL: European Commission, Joint Research Centre, CC BY 4.0. Cite the datasets as listed in METHODOLOGY.md.
- Census tables and atlas maps: Bangladesh Bureau of Statistics.
- The boundaries of four paurashavas (Palashbari, Pirganj in Rangpur, Birol, Debiganj) come from OpenStreetMap,
  © OpenStreetMap contributors, Open Database License (ODbL).
- The Dhaka boundary was made from a ward shapefile of the two Dhaka city corporations. Its licence is not known to us.

The boundaries were traced for statistics. They are not official and have no legal meaning.
