"""Possible values for 2022-2030, alternative 1.

A  both rates as in 2011-2022
B  population growth 25% slower        C  population growth 25% faster
D  built-up area follows the GHSL projection for 2030, population growth as in 2011-2022
The 25% is an assumption of this study, not an official projection.
"""
import pandas as pd

from alternative_1_inside_boundary import inside_values
from common import DATA, RESULTS, summarise


def main():
    u = inside_values()
    u["built_2030_km2"] = pd.read_csv(DATA / "ghsl_built_up_by_unit.csv").set_index("id").built_m2_2030 / 1e6
    s = summarise(u, "built_2011_km2", "built_2022_km2", "pop2011", "pop2022").set_index("group")
    v30 = summarise(u, "built_2022_km2", "built_2030_km2", "pop2011", "pop2022").set_index("group").built_2022_km2
    s = s.loc[["City corporations", "Paurashavas, core", "Combined"]]
    lcr30 = (v30 - s.built_2022_km2) / s.built_2022_km2 / (2030 - 2022)
    out = pd.DataFrame({
        "A_same_trend": s.lcr / s.pgr,
        "B_population_25pct_slower": s.lcr / (s.pgr * .75),
        "C_population_25pct_faster": s.lcr / (s.pgr * 1.25),
        "D_ghsl_projection": lcr30 / s.pgr,
    }).dropna()
    RESULTS.mkdir(exist_ok=True)
    out.round(6).to_csv(RESULTS / "scenarios_2030.csv")
    print(out.round(2).to_string())


if __name__ == "__main__":
    main()
