import os

"""Local run 001, specific to the exact input archive and audited star list."""
import importlib.metadata as md
import json
import math
from pathlib import Path

import pandas as pd

assert md.version("exotic") == "4.3.1"
read = lambda s: json.loads(Path(s).read_text())
d = read("run_001/inits.json")
original = read("run_001/inits.json")
u = d["user_info"]
ids = [
    "4609131509318715136",
    "4609144123640581632",
    "4609304652337318656",
    "4609079905289480832",
    "4609115295819942528",
]
c = pd.read_csv("qa/candidates.csv", dtype={"id": str}).set_index("id").loc[ids]
assert all(c.peak < 3300) and not c["var"].iloc[1:].any()
c.to_csv("qa/selection.csv")
xy = c[["x", "y"]].round().astype(int).values.tolist()
u.update(
    {
        "Directory with FITS files": str(Path("run_001/science").resolve()),
        "Directory to Save Plots": str(Path("run_001/products").resolve()),
        "Secondary Observer Codes (blank if none)": "MOBS",
        "Pixel Binning": "2x2",
        "Filter Name (aavso.org/filters)": "MObs CV",
        "Target Star X & Y Pixel": str(xy[0]),
        "Comparison Star(s) X & Y Pixel": str(xy[1:]),
    }
)
n = read("sources/exotic_retrieved.json")
ps = pd.read_csv("sources/nea_ps.csv", float_precision="round_trip")
m = ps[ps.pl_refname.str.contains("MANNADAY_ET_AL__2022")].iloc[0]
k = ps[ps.pl_refname.str.contains("KOKORI_ET_AL__2023")].iloc[0]
assert (
    m.pl_tsystemref == "BJD-TDB" and ps[ps.default_flag == 1].iloc[0].pl_orbeccen == 0.0
)
for key, col in [
    ("Star Effective Temperature", "st_teff"),
    ("Star Metallicity", "st_met"),
    ("Star Surface Gravity", "st_logg"),
]:
    assert [v for a, v in n.items() if a.startswith(key)] == [
        k[col],
        k[col + "err1"],
        k[col + "err2"],
    ]
# Input name retained exactly as required by 4.3.1. Code uses the numeric epoch directly on the BJD_TDB axis.
n.update(
    {
        "Orbital Period (days)": m.pl_orbper,
        "Orbital Period Uncertainty": m.pl_orbpererr1,
        "Published Mid-Transit Time (BJD-UTC)": m.pl_tranmid,
        "Mid-Transit Time Uncertainty": m.pl_tranmiderr1,
        "Orbital Eccentricity (0 if null)": 0.0,
        "Argument of Periastron (deg)": 0.0,
    }
)
for key, col in [
    ("Ratio of Planet to Stellar Radius (Rp/Rs)", "pl_ratror"),
    ("Ratio of Distance to Stellar Radius (a/Rs)", "pl_ratdor"),
    ("Orbital Inclination (deg)", "pl_orbincl"),
]:
    n[key] = m[col]
    n[key + " Uncertainty"] = math.sqrt(abs(m[col + "err1"] * m[col + "err2"]))
assert n.keys() == d["planetary_parameters"].keys()
d["planetary_parameters"] = n
d["optional_info"]["Random Seed"] = 142011
for key in [
    "Target Star X & Y Pixel",
    "Comparison Star(s) X & Y Pixel",
    "Plate Solution? (y/n)",
    "Add Comparison Stars from AAVSO? (y/n)",
]:
    assert u[key] == original["user_info"][key]
assert d["planetary_parameters"] == original["planetary_parameters"]
assert u["AAVSO Observer Code (blank if none)"] == os.environ["OBSERVER"]
assert u["Plate Solution? (y/n)"] == u["Add Comparison Stars from AAVSO? (y/n)"] == "n"
Path("run_001/inits.json").write_text(json.dumps(d, indent=2))
print(json.dumps(d, indent=2))
