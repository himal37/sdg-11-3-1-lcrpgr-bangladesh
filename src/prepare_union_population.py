"""Rebuild data/union_population_2011_2022.csv from the BBS reports (only needed to check or change that file).

Put the two PDF files in data/bbs_pdf/ as
    union_statistics_2011.pdf    Population and Housing Census 2011, Union Statistics, Table U01
    union_statistics_2022.pdf    Population and Housing Census 2022, Union Statistics, Table U 01
Needs `pdftotext` (poppler) and the adm4 boundaries in data/admin. Links are in data/README.md.

The two tables have no common key: 2011 rows carry a code, 2022 rows only a name. Upazilas are matched first,
by name and by the names of their unions, then the unions inside each upazila.
"""
import difflib
import re
import subprocess

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment

from common import ADMIN, DATA

PDF = DATA / "bbs_pdf"


def text(name):
    return subprocess.run(["pdftotext", "-layout", str(PDF / name), "-"], check=True, capture_output=True,
                          text=True).stdout.splitlines()


def read_2011():
    rows, upazila = [], {}
    for line in text("union_statistics_2011.pdf"):
        m = re.match(r"\s*(\d\d) (\d\d) (\d\d) (\d\d)\s+(.+?)\s{2,}([\d, ]+)", line)
        if m and not m[5].lower().startswith("ward"):
            v = [int(x) for x in re.findall(r"\d+", m[6])]
            # columns: area (may be missing), households, both sexes, male, female, ...
            k = next((j for j in range(1, min(4, len(v) - 2)) if v[j] == v[j + 1] + v[j + 2]), None) if len(v) >= 5 else None
            if k is not None:
                rows.append((m[2] + m[3] + m[4], m[5].strip(), v[k]))
        m = re.match(r"\s*(\d\d) (\d\d) (\d\d)\s+(.+?) Total\s+([\d ]+)", line)
        if m:
            upazila[m[2] + m[3]] = re.sub(" Upazila| Thana", "", m[4].strip())
    return pd.DataFrame(rows, columns=["code", "name", "pop"]), upazila


def read_2022():
    lines = text("union_statistics_2022.pdf")
    start = [i for i, x in enumerate(lines) if "Table U 01" in x][-1]
    end = next(i for i, x in enumerate(lines) if re.search(r"Table U ?02", x) and i > start)
    skip = "Total|Union Stat|Household|Populat|Age|Sex|Female|Floating|Except|Census|General|Others|Institu"
    raw = []
    for line in lines[start:end]:
        line = line.replace("\x0c", "")
        m = re.match(r"\s*([A-Z][^\d]*?)\s+(\d[\d ]*)$", line[:400])
        if m and len(m[2].split()) > 12:
            raw.append([m[1].strip(), [int(x) for x in m[2].split()]])
        elif line.strip() and not re.search(r"\d", line) and len(line.strip()) < 28 and raw and not re.search(skip, line):
            raw[-1][0] += " " + line.strip()                    # name continued on the next line
    rows, upazila = [], None
    for name, v in raw:
        # both sexes = male + female, or up to 60 more (hijra are counted separately)
        k = next((j for j in range(3, 7) if j + 2 < len(v) and
                  (v[j] == v[j + 1] + v[j + 2] or (0 <= v[j] - v[j + 1] - v[j + 2] <= 60 and v[j] > 200))), None)
        if k is None or re.search("Division|District|Zila", name):
            continue
        if re.search("Upazila|Thana", name):
            upazila = name
        else:
            rows.append((upazila, re.sub(" Union$", "", name), v[k]))
    d = pd.DataFrame(rows, columns=["upazila", "name", "pop"])
    return d[~d.name.isin(["Union Total", "Chattogram"]) | (d["pop"] < 400000)].copy()


SPELLING = [("dakkhin", "dakshin"), ("poschim", "paschim"), ("pashchim", "paschim"), ("ee", "i"), ("oo", "u"),
            ("ou", "u"), ("j", "z"), ("v", "b"), ("w", "o"), ("aa", "a")]


def similar(a, b):
    out = []
    for s in (a, b):
        s = re.sub(r"(union|upazila|thana|\(.*?\)|part|[^a-z])", "", s.lower())
        for p, q in SPELLING:
            s = s.replace(p, q)
        out.append(s)
    return difflib.SequenceMatcher(None, *out).ratio()


def match(a, b, adm4, upazila_2011):
    zila = dict(zip(adm4.ADM2_PCODE.str[-2:], adm4.ADM2_EN))
    upazila = dict(zip(adm4.ADM3_PCODE.str[-4:], adm4.ADM3_EN))
    b["block"] = (b.upazila != b.upazila.shift()).cumsum()
    new = {k: (q["upazila"].iloc[0], list(q["name"]), list(q["pop"])) for k, q in b.groupby("block")}
    old = {k: q for k, q in a.groupby(a.code.str[:4])}
    # upazilas
    cand = []
    for k, q in old.items():
        name = upazila.get(k, upazila_2011.get(k, ""))
        for j, (n, names, _) in new.items():
            s = similar(name, n)
            if s >= .55:
                m = np.array([[similar(x, y) for y in names] for x in q["name"]])
                best = np.sort(m.max(1))[::-1][:min(len(q), len(names))].mean()
                cand.append((s * .4 + best * .6, k, j))
    pair = {}
    for s, k, j in sorted(cand, reverse=True):
        if s >= .75 and k not in pair and j not in pair.values():
            pair[k] = j
    # unions inside each upazila
    found = {}
    for k, j in pair.items():
        q, (_, names, pops) = old[k], new[j]
        m = np.array([[similar(x, y) for y in names] for x in q["name"]])
        for r, c in zip(*linear_sum_assignment(-m)):
            growth = pops[c] / q["pop"].iloc[r]
            if m[r, c] >= .6 or (m[r, c] >= .42 and .7 < growth < 1.8):
                found[q.code.iloc[r]] = (names[c], pops[c])
    # remaining unions: look in the other upazilas of the same zila
    by_zila = {}
    for k, j in pair.items():
        by_zila.setdefault(k[:2], []).append(j)
    used = {(k[:2], v[0]) for k, v in found.items()}
    for k, n, p in zip(a.code, a["name"], a["pop"]):
        if k in found:
            continue
        c = [(similar(n, x), x, y) for j in by_zila.get(k[:2], []) for x, y in zip(new[j][1], new[j][2])
             if (k[:2], x) not in used]
        if c and max(c)[0] >= .85 and .7 < max(c)[2] / p < 3:
            found[k] = max(c)[1:]
            used.add((k[:2], found[k][0]))
    out = pd.DataFrame(dict(union_code=a.code, zila=a.code.str[:2].map(zila), upazila=a.code.str[:4].map(upazila),
                            name_2011=a["name"], name_2022=a.code.map({k: v[0] for k, v in found.items()}),
                            pop2011=a["pop"], pop2022_census=a.code.map({k: float(v[1]) for k, v in found.items()})))
    # No match, or a fall of more than 25% (split or merged union): 2011 population x median growth of the upazila
    growth = out.pop2022_census / out.pop2011
    good = growth >= .75
    med = growth[good].groupby(a.code[good].str[:4]).median()
    med_zila = growth[good].groupby(a.code[good].str[:2]).median()
    est = out.pop2011 * a.code.str[:4].map(med).fillna(a.code.str[:2].map(med_zila))
    out["pop2022_used"] = out.pop2022_census.where(good, est)
    out["method"] = np.where(growth.isna(), "upazila_growth_no_match",
                             np.where(good, "census", "upazila_growth_split_or_merged"))
    return out


def main():
    a, upazila = read_2011()
    out = match(a, read_2022(), gpd.read_file(next(ADMIN.glob("*adm4*.shp")), ignore_geometry=True), upazila)
    out.to_csv(DATA / "union_population_2011_2022.csv", index=False)
    print(out.method.value_counts().to_string())


if __name__ == "__main__":
    main()
