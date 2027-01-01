"""Secondary tests only. Use the release's own lc_fitter and transit function on the saved EXOTIC photometry."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from exotic.api.elca import lc_fitter

D = Path("run_001")
a = np.load(D / "apertures.npz")
f = np.load(D / "fit_arrays.npz")
p = json.loads((D / "accepted.json").read_text())["planet"]
s = json.loads((D / "posterior_summary.json").read_text())
obs = pd.read_csv("qa/times.csv")
t = a["times"]
am = a["airmass"]
tc = p["midT"] + round((t.mean() - p["midT"]) / p["pPer"]) * p["pPer"]
assert np.all(a["goodmask"]) and np.allclose(t, f["time"], rtol=0, atol=1e-9)
out = Path("qa/tests")
out.mkdir(exist_ok=True)


def run(name, i=8, j=11, ref=0, alt=0, wide=False, seed=0):
    np.random.seed(seed)
    # No rejection. Retain native data and errors for cut, broad bounds and baseline tests.
    base = i == 8 and j == 11 and ref == 0
    if base:
        y = f["data"]
        e = f["dataerr"]
    else:
        y = a["target"][:, i, j].copy()
        if ref:
            y /= a["comp%d" % ref][:, i, j]
        oot = np.abs(t - tc) > 45 / 1440
        y /= np.median(y[oot])
        baseline = np.exp(np.polyval(np.polyfit(am[oot], np.log(y[oot]), 1), am))
        e = baseline * np.std(y[oot] / baseline[oot])
    ok = obs.alt_hdr.values >= alt
    assert (y > 0).all() and (e > 0).all()
    prior = {k: v for k, v in s["params"].items() if k != "a1"}
    prior.update(rprs=p["rprs"], inc=p["inc"], tmid=tc, a2=0)
    bounds = dict(s["bounds"])
    if wide:
        bounds.update(tmid=[tc - 15 / 1440, tc + 15 / 1440], rprs=[0, 0.30])
    print("START", name, seed, ok.sum(), flush=True)
    m = lc_fitter(t[ok], y[ok], e[ok], am[ok], prior, bounds, mode="ns", verbose=False)
    r = m.results
    pars = m.parameters
    sam = r["samples"]
    np.savez_compressed(
        out / (name + ".npz"),
        samples=sam,
        flux=m.data,
        err=m.dataerr,
        frame=np.flatnonzero(ok) + 1,
        model=m.transit,
        baseline=m.airmass_model,
        det=m.detrended,
    )
    row = dict(
        case=name,
        seed=seed,
        ref=ref,
        alt=alt,
        wide=wide,
        n=int(ok.sum()),
        ap=a["apers"][i],
        ann=a["annuli"][j],
        rprs=pars["rprs"],
        rprs_sd=m.errors["rprs"],
        rprs_med=np.median(sam[:, 0]),
        area_pct=100 * pars["rprs"] ** 2,
        model_drop_pct=100 * (1 - m.transit.min()),
        tmid=pars["tmid"],
        oc_min=(pars["tmid"] - tc) * 1440,
        sigma_min=m.errors["tmid"] * 1440,
        oc_med_min=(np.median(sam[:, 1]) - tc) * 1440,
        inc=pars["inc"],
        a2=pars["a2"],
        scatter_pct=100 * np.std(m.residuals) / np.median(m.data),
        det_scatter_pct=100 * np.std(m.detrended - m.transit),
        oot_err_pct=100 * np.median(m.dataerr / m.airmass_model),
        ESS=r["ess"],
        logzerr=r["logzerr"],
        ncall=r["ncall"],
    )
    print(
        "DONE",
        name,
        *(
            round(row[k], 4)
            for k in (
                "rprs",
                "area_pct",
                "model_drop_pct",
                "oc_min",
                "sigma_min",
                "scatter_pct",
                "ESS",
            )
        ),
        flush=True,
    )
    return row


cases = (
    [
        ("repeat", {}),
        ("alt20", dict(alt=20)),
        ("alt25", dict(alt=25)),
        ("wide", dict(wide=True)),
    ]
    + [("K%d" % j, dict(ref=j)) for j in range(1, 5)]
    + [
        ("ap_small", dict(i=6)),
        ("ap_large", dict(i=11)),
        ("ann_small", dict(j=4)),
        ("ann_large", dict(j=17)),
    ]
)
rows = []
for n, (name, params) in enumerate(cases):
    rows.append(run(name, **params, seed=20270101 + n))
    pd.DataFrame(rows).to_csv("qa/sensitivity.csv", index=False)
