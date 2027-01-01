# SDG 11.3.1 in Bangladesh, 2011-2022: method and results

## Contents

1. [The indicator](#1-the-indicator)
2. [Data](#2-data)
3. [Alternative 1: inside the administrative boundary](#3-alternative-1-inside-the-administrative-boundary)
4. [Alternative 2: with the urban land outside](#4-alternative-2-with-the-urban-land-outside)
5. [Results](#5-results)
6. [Checks](#6-checks)
7. [Scenarios for 2030](#7-scenarios-for-2030)
8. [Limitations](#8-limitations)
9. [References](#9-references)

## 1. The indicator

SDG target 11.3 asks for inclusive and sustainable urbanisation. Indicator 11.3.1 compares how fast a city uses land with
how fast its population grows. The UN metadata [1] defines it as:

$$LCR = \frac{V_2 - V_1}{V_1} \cdot \frac{1}{t} \qquad PGR = \frac{\ln(Pop_2 / Pop_1)}{t} \qquad LCRPGR = \frac{LCR}{PGR}$$

$V$ is the built-up area, $Pop$ the population of the same area and $t$ the number of years. Both rates must cover the
same period. Here that is 2011-2022, the years of the last two censuses, so $t = 11$.

| LCRPGR | Meaning |
|---|---|
| below 1 | population grows faster than built-up area; the city becomes denser |
| 1 | both grow at the same rate |
| above 1 | built-up area grows faster than population; the city spreads out |

A low value is not necessarily good, as it can also point to overcrowding and a shortage of housing.

The metadata has two secondary indicators, which are also calculated: built-up area per person ($V / Pop$) and total
change in built-up area ($(V_2 - V_1) / V_1$).

## 2. Data

| Input | Dataset | Used for |
|---|---|---|
| Built-up area | GHSL GHS-BUILT-S R2023A, 100 m, m² of building footprint per cell; 2010, 2015, 2020, 2025 [2] | both |
| Built / not built map | GHSL GHS-BUILT-C (MSZ) R2023A, 10 m, 2018 [3] | alternative 2 |
| Water | GHSL GHS-LAND R2022A, 100 m, 2018 [4] | alternative 2 |
| Population 2022 | BBS, Population and Housing Census 2022, Urban Area Report, enumerated population [5] | both |
| Population 2011 | BBS, Population and Housing Census 2011, Union Statistics, Table U01, enumerated population [6] | both |
| Union population | BBS Union Statistics 2011 and 2022, Table U01 [6, 7] | alternative 2 |
| Boundaries | BBS Small Area Atlas and other sources, see 3.1 [8] | both |
| Union boundaries | BBS administrative boundaries, edition of 13 November 2020, published by OCHA [9] | alternative 2 |

"Built-up" means the area covered by roofed buildings. This is what GHS-BUILT-S measures and it is close to the
definition in the metadata. Roads, yards and open spaces are not included.

GHSL has observed satellite epochs in 2014 and 2018. The 2010, 2015 and 2020 values are modelled from those
observations, and 2025 is a projection.

## 3. Alternative 1: inside the administrative boundary

Code: [`src/alternative_1_inside_boundary.py`](src/alternative_1_inside_boundary.py)

### 3.1 Boundaries

No single up-to-date GIS file of all city corporations and paurashavas was found, so the boundaries were put together
from several sources:

| Units | Number | Source |
|---|---:|---|
| Dhaka North and South | 1 | ward shapefile, wards dissolved |
| Chattogram | 1 | BBS adm4 boundaries, 41 wards dissolved |
| Other nine city corporations | 9 | traced from the maps of the BBS Small Area Atlas |
| Paurashavas with an atlas map | 305 | traced from those maps |
| Paurashavas, other sources | 21 | mauza lists (9), small-scale upazila maps (8), OpenStreetMap (4) |

- Each atlas map was placed with its printed coordinates. These can be off by several hundred metres, so city boundaries
  were shifted to fit rivers in satellite data and paurashava boundaries to fit OpenStreetMap roads. After the shift the
  median gap between roads on the paurashava maps and in OpenStreetMap is 8 m.
- For 313 paurashavas the mapped area could be compared with the area printed by BBS: 208 agree within 10%, and 53 differ by
  more than 25%. In those cases the mapped line was kept, because rescaling to the printed area made the fit with the
  roads worse.
- The same, current boundary is used for 2011 and 2022. Otherwise an enlarged boundary would look like growth.

The digitising itself is not part of this repository. The result is in `data/boundaries.gpkg`, and the source of each
line is in `data/units.csv`.

### 3.2 Built-up area

1. Every 100 m cell of GHS-BUILT-S holds the building footprint in m². The values of all cells inside the boundary are
   added up. A cell with 1,676 m² counts as 1,676 m², not as a full hectare.
2. A cell cut by the boundary counts with the share of the cell that lies inside.
3. The GHSL epochs are moved to the census years by linear interpolation:

$$V_{2011} = V_{2010} + \tfrac{1}{5}(V_{2015} - V_{2010}) \qquad V_{2022} = V_{2020} + \tfrac{2}{5}(V_{2025} - V_{2020})$$

The two values for 2011 and 2022 are estimates of this study, not published GHSL figures.

### 3.3 Population

Census figures are used, not the GHSL population grid, because for paurashavas the grid does not agree with the census.

Six city corporations were formed or enlarged after 2011. Their 2011 population is the sum of the areas that made up the
present city at that time:

| City | Areas added up | Population 2011 |
|---|---|---:|
| Dhaka (North and South) | Dhaka City Corporation, 17 unions added later, cantonment without Savar | 8,906,039 |
| Gazipur | Gazipur and Tongi paurashavas, 6 unions, cantonment | 1,626,077 |
| Narayanganj | Narayanganj, Siddhirganj and Kadamrasul paurashavas | 709,381 |
| Rangpur | Rangpur paurashava, 7 unions, cantonment | 568,185 |
| Mymensingh | Mymensingh paurashava and 19 mauzas, two of them in part | 423,103 |
| Cumilla | Comilla and Comilla Sadar Dakshin paurashavas | 326,386 |

Each part with its page number is in `data/enlarged_city_population_2011.csv`.

### 3.4 Which units are in the totals

| Group | Paurashavas | Rule |
|---|---:|---|
| `core` | 273 | boundary and both census figures are usable |
| `supplementary` | 38 | at least one of: population growth above 4% a year, or signs that the boundary was enlarged after 2011; growth below 0.2% a year or a fall; boundary from a mauza list, a small-scale map or OpenStreetMap; approximate map position |
| `no_2011_population` | 15 | no separate 2011 figure, mostly paurashavas formed later; no PGR possible |

All 11 city areas are in `core`. Sreepur (Gazipur) grew by more than 4% a year and is kept in `core`. With the 38
supplementary paurashavas the paurashava value is 0.61 instead of 0.63.

### 3.5 Group values

The value of a group (city corporations, paurashavas, a division, combined) is not a mean of ratios. The built-up areas
and populations of all its units are added up first, then the ratio is calculated once. A very small town with an extreme
ratio therefore has little weight.

**Example, 11 city areas:**

| Step | Calculation | Result |
|---|---|---:|
| Built-up area 2011 | 208.49 + (220.19 − 208.49) ÷ 5 | 210.83 km² |
| Built-up area 2022 | 224.15 + (227.12 − 224.15) × 2 ÷ 5 | 225.34 km² |
| LCR | (225.34 − 210.83) ÷ 210.83 ÷ 11 | 0.63% a year |
| PGR | ln(21,122,930 ÷ 17,060,358) ÷ 11 | 1.94% a year |
| LCRPGR | 0.63% ÷ 1.94% | **0.32** |

## 4. Alternative 2: with the urban land outside

Code: [`src/alternative_2_with_outside.py`](src/alternative_2_with_outside.py)

The metadata encourages measuring the real extent of a city rather than only its administrative area. It gives no fixed
distance for how far to go. A buffer of the same width everywhere would add farmland around some cities and miss
suburbs of others, so the extent of each city is worked out from building density, with the rule in the UN-Habitat
training module [10].

### 4.1 Urban extent

![Steps for Khulna](figures/urban_extent_steps_khulna.png)

The work is done on a 30 m grid, the pixel size of the module.

1. **Built or not.** A pixel is built if GHS-BUILT-C puts it in a "built spaces" class (11-15 residential, 21-25
   non-residential). No extra threshold is needed.
2. **Density.** For each pixel, the share of built pixels in the surrounding circle of 1 km² (radius 564 m) is calculated.
3. **Urban pixels.** Built pixels with a share of 25% or more are urban. Those below are rural and left out.
4. **Open space.** Open land within 100 m of an urban pixel is added, and so is open land under 200 ha that is fully
   enclosed. Water is left out.
5. **Nearby clusters.** Each cluster is widened until its area has grown by 25%. Clusters that then touch the main cluster
   of the city belong to the same extent.
6. **No double counting.** Each piece of land outside the boundaries is given to the nearest city corporation or
   paurashava only.

The module sets the 1 km² circle, the 25% limit, the 100 m fringe and the 25% growth rule. The remaining choices were made for this study: using
GHS-BUILT-C as the built map, the 200 ha limit as applied here, sampling the 10 m map every 30 m, and searching up to 20 km around
cities and 10 km around paurashavas. For clusters other than the main one, the width of the 25% ring is calculated as if the
cluster were a circle.

The 2018 map is used only to draw this extent. It stays the same for both years. Built-up area in 2011 and 2022 comes from
GHS-BUILT-S, as in alternative 1.

### 4.2 Population outside the boundary

The census has no figure for the part of a union that belongs to the urban extent. It is estimated from the buildings:

$$Pop_{out} = \sum_u Pop_u \cdot \frac{V_{u,out}}{V_u}$$

$Pop_u$ is the census population of union $u$, $V_u$ its built-up area outside all cities and paurashavas, and $V_{u,out}$ the
part of $V_u$ inside the extent. This is done separately for 2011 and 2022. It assumes that a square metre of building houses the same
number of people everywhere in a union.

The 2011 and 2022 union tables have no common code, so unions were matched by name inside each upazila. Of 4,553 unions,
4,271 use the 2022 census figure. For the other 282 (no match, or a fall of more than 25% that points to a split or merger), the
2011 population is multiplied by the median growth of the unions in the same upazila.

**Example, Khulna.** Jalma union had 107,822 people in 2022, and 30.1% of its building area lies in the urban extent of
Khulna, so 32,419 people are counted. All unions together give 150,421 people outside the boundary in 2022.

### 4.3 The indicator

Inside and outside are added, then the formulas of section 1 are used. For Khulna:

| | 2011 | 2022 |
|---|---:|---:|
| Built-up area, inside + outside | 12.13 + 2.10 = 14.23 km² | 12.92 + 2.31 = 15.23 km² |
| Population, inside + outside | 809,624 | 869,978 |

The value changes from 0.80 to 0.98. If a city has no urban land outside its boundary, both alternatives give the same value.

## 5. Results

### 5.1 Totals

| | Units | Built-up 2011, km² | Built-up 2022, km² | Population 2011 | Population 2022 | LCR | PGR | Alt. 1 | Alt. 2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| City corporations | 11 | 210.8 | 225.3 | 17,060,358 | 21,122,930 | 0.63% | 1.94% | 0.32 | 0.31 |
| Paurashavas | 273 | 242.9 | 274.3 | 12,203,489 | 14,996,332 | 1.17% | 1.87% | 0.63 | 0.59 |
| **Combined** | **284** | **453.7** | **499.6** | **29,263,847** | **36,119,262** | **0.92%** | **1.91%** | **0.48** | **0.46** |

All columns except the last are for alternative 1. The urban land added in alternative 2 is 112.2 km² around the cities and
88.2 km² around the 273 paurashavas.

Built-up area per person fell from 15.5 to 13.8 m² (cities 12.4 to 10.7, paurashavas 19.9 to 18.3). Total built-up area
grew by 10.1% (cities 6.9%, paurashavas 12.9%).

### 5.2 City corporations

| City | Built-up 2011, km² | Built-up 2022, km² | LCR | PGR | Alt. 1 | Urban land outside, km² | Alt. 2 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Dhaka | 68.4 | 71.7 | 0.43% | 1.32% | 0.32 | 27.9 | 0.32 |
| Chattogram | 35.2 | 36.5 | 0.33% | 2.04% | 0.16 | 18.7 | 0.17 |
| Gazipur | 33.8 | 37.8 | 1.05% | 4.53% | 0.23 | 0.2 | 0.23 |
| Rangpur | 10.5 | 12.1 | 1.34% | 2.01% | 0.67 | 0.0 | 0.67 |
| Narayanganj | 12.0 | 12.4 | 0.34% | 2.83% | 0.12 | 36.7 | 0.15 |
| Cumilla | 6.4 | 7.0 | 0.76% | 2.72% | 0.28 | 6.0 | 0.28 |
| Mymensingh | 8.4 | 8.8 | 0.39% | 2.82% | 0.14 | 0.0 | 0.14 |
| Rajshahi | 9.8 | 10.2 | 0.43% | 1.92% | 0.22 | 2.1 | 0.22 |
| Sylhet | 8.4 | 8.5 | 0.15% | 0.95% | 0.16 | 9.9 | 0.15 |
| Khulna | 12.1 | 12.9 | 0.59% | 0.74% | 0.80 | 10.6 | 0.98 |
| Barishal | 5.7 | 7.4 | 2.86% | 2.23% | 1.28 | 0.1 | 1.33 |

Ten of the eleven are below 1. In Barishal built-up area grew faster than population.

### 5.3 Paurashavas by division

| Division | Paurashavas | Alt. 1 | Alt. 2 |
|---|---:|---:|---:|
| Barisal | 22 | 1.67 | 1.70 |
| Chittagong | 54 | 0.78 | 0.78 |
| Dhaka | 51 | 0.50 | 0.42 |
| Khulna | 26 | 0.99 | 1.03 |
| Mymensingh | 24 | 0.62 | 0.62 |
| Rajshahi | 58 | 0.45 | 0.45 |
| Rangpur | 23 | 0.64 | 0.65 |
| Sylhet | 15 | 0.51 | 0.52 |

The median of the 273 paurashavas is 0.79. In 167 the value is 1 or less, in 106 it is above 1. In Nalchity (Barisal division)
the ratio is 86.7, because the population hardly changed. It is kept in the totals; without it the paurashava value would be 0.62
and that of Barisal division 1.39.

## 6. Checks

- **Two ways of measuring.** The built-up area of all 337 units was measured in Google Earth Engine and again from the
  original JRC files. The largest difference for a unit is 0.23%; the total differs by less than 0.01%. Repeat it with
  `--measure`.
- **Population.** The 2022 populations of the 326 paurashavas add up exactly to the published total, 17,892,981.
- **Code.** The scripts in this repository give the same values as the Excel workbooks in `results/workbooks/` for all 337
  units, in both alternatives.
- **Assumptions of alternative 2.**

| Changed assumption | Cities | Paurashavas |
|---|---:|---:|
| Alternative 2 as described | 0.31 | 0.59 |
| Built = at least 10% building in a 100 m cell (GHS-BUILT-S 2020) | 0.33 | 0.60 |
| Built = at least 15% | 0.32 | 0.58 |
| Built = at least 20% | 0.31 | 0.58 |
| Union shares of 2011 kept for 2022 | 0.31 | 0.57 |
| Density outside equal to density inside | 0.31 | 0.58 |

- **Other satellite products.** With the same boundaries and populations, two 30 m products that also count roads and other
  paved surfaces give higher values. These runs are not part of this repository.

| Product | Period | Cities | Paurashavas |
|---|---|---:|---:|
| GHSL (this study) | 2011-2022 | 0.32 | 0.63 |
| GLC_FCS30D v2 [11] | 2011-2022 | 0.44 | 0.79 |
| GLC_FCS30D v2 | 2011-2020 | 0.62 | 1.03 |
| GISA-new [12] | 2011-2021 | 0.74 | 0.97 |

Cities are below 1 in every product. For paurashavas the result depends on the product.

## 7. Scenarios for 2030

Code: [`src/scenarios_2030.py`](src/scenarios_2030.py). Alternative 1, period 2022-2030.

| Scenario | Cities | Paurashavas | Combined |
|---|---:|---:|---:|
| A. Both rates as in 2011-2022 | 0.32 | 0.63 | 0.48 |
| B. Population growth 25% slower | 0.43 | 0.84 | 0.64 |
| C. Population growth 25% faster | 0.26 | 0.50 | 0.38 |
| D. Built-up area follows the GHSL projection for 2030 | 0.10 | 0.31 | 0.21 |

The 25% is an assumption that shows how sensitive the value is. It is not an official population projection. The metadata sets no
numerical target for this indicator.

## 8. Limitations

1. The 2022 built-up area is partly a projection, because the GHSL value for 2025 is one.
2. Most boundaries were traced from printed maps and can differ slightly from the official lines. For Sylhet the 27 wards of the
   2022 census are used; the extension of 2021 is not included.
3. 53 of 326 paurashavas are not in the totals, and towns without city or paurashava status are not covered. The values are
   not a full national urban figure.
4. In alternative 2 the population outside is an estimate. In 18 units it falls by more than 15% between 2011 and
   2022, among them Bagerhat, Domar and Barishal. In most of them the outside area is very small. Alternative 2 should be
   read for groups, not for these single units.
5. The extent of alternative 2 is fixed in 2018, so later expansion can be missed.
6. Urban land that does not connect to a city or paurashava is not counted. The largest case found is about 53 km² in Savar
   upazila, mostly in Ashulia, Yearpur and Dhamsona unions. Other places were not checked in the same detail.
7. If the population hardly changes, the ratio becomes very large or negative. Single paurashava values need care.
8. Compare over time only with the same data and the same method.
9. No field survey was made.

## 9. References

1. UN-Habitat / UNSD (2025). *SDG indicator 11.3.1 metadata*, 23 April 2025. <https://unstats.un.org/sdgs/metadata/files/Metadata-11-03-01.pdf>
2. Pesaresi, M., & Politis, P. (2023). *GHS-BUILT-S R2023A - GHS built-up surface grid, derived from Sentinel2 composite and Landsat, multitemporal (1975-2030)*. European Commission, Joint Research Centre. <https://doi.org/10.2905/9F06F36F-4B11-47EC-ABB0-4F8B7B1D72EA>
3. Pesaresi, M., & Politis, P. (2023). *GHS-BUILT-C R2023A - GHS Settlement Characteristics, derived from Sentinel2 composite (2018) and other GHS R2023A data*. European Commission, Joint Research Centre. <https://doi.org/10.2905/3C60DDF6-0586-4190-854B-F6AA0EDC2A30>
4. European Commission (2023). *GHSL Data Package 2023*. Publications Office of the European Union. JRC133256. <https://doi.org/10.2760/098587>
5. Bangladesh Bureau of Statistics. *Population and Housing Census 2022, Urban Area Report*. <https://bbs.gov.bd/pages/static-pages/6922e073933eb65569e27220>
6. Bangladesh Bureau of Statistics. *Population and Housing Census 2011, Union Statistics*. <https://bbs.gov.bd/pages/static-pages/6922dc4e933eb65569e0f9dc>
7. Bangladesh Bureau of Statistics. *Population and Housing Census 2022, Union Statistics*. Same page as 5.
8. Bangladesh Bureau of Statistics. *Small Area Atlas of Bangladesh*, by district. <https://bbs.gov.bd/pages/static-pages/6922e05a933eb65569e26a69>
9. OCHA / Bangladesh Bureau of Statistics. *Bangladesh - Subnational Administrative Boundaries*. <https://data.humdata.org/dataset/cod-ab-bgd>
10. UN-Habitat (2021). *SDG Indicator 11.3.1 Training Module: Land Use Efficiency*. Nairobi. <https://unhabitat.org/sites/default/files/2021/08/indicator_11.3.1_training_module_land_use_efficiency.pdf>
11. Zhang, X., et al. (2024). GLC_FCS30D. *Earth System Science Data*, 16, 1353-1381. <https://doi.org/10.5194/essd-16-1353-2024>
12. Ren, H., Huang, X., Yang, J., & Zhou, G. (2025). Improving 30-meter global impervious surface area (GISA) mapping. *ISPRS Journal of Photogrammetry and Remote Sensing*, 220, 354-376. Data: <https://doi.org/10.5281/zenodo.14848113>
