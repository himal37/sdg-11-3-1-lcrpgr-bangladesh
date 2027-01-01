"""Compare fresh results with the published values. Run after both alternatives and scenarios_2030.py."""
import sys

import pandas as pd

from common import RESULTS

GROUPS = ("City corporations", "Paurashavas, core", "Combined")
EXPECTED = {
    "alternative_1_summary.csv": (0.32, 0.63, 0.48),
    "alternative_2_summary.csv": (0.31, 0.59, 0.46),
}


def main():
    ok = True
    for name, want in EXPECTED.items():
        s = pd.read_csv(RESULTS / name).set_index("group")
        for g, w in zip(GROUPS, want):
            v = s.loc[g, "lcrpgr"]
            good = round(v, 2) == w
            ok &= good
            print(f"{name:28s} {g:20s} {v:.4f}  expected {w:.2f}  {'ok' if good else 'DIFFERENT'}")
    v = pd.read_csv(RESULTS / "scenarios_2030.csv", index_col=0).loc["Combined"].round(2).tolist()
    good = v == [0.48, 0.64, 0.38, 0.21]
    print("scenarios_2030.csv, combined", v, "ok" if good else "DIFFERENT")
    sys.exit(0 if ok and good else 1)


if __name__ == "__main__":
    main()
