import os

"""Read-only verification of EXOTIC 4.3.1 results. Does not produce submission files."""
import sys


def offline(event, args):
    if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
        raise OSError("Offline QC. Optional database refresh disabled.")


sys.addaudithook(offline)

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
from astropy.io import fits
from astropy.time import Time
from astropy.wcs import WCS
from exotic.api.elca import transit
from scipy.stats import spearmanr

D = Path("run_001")
Q = Path("qa")
P = D / "products/temp"
cfg = json.loads((D / "accepted.json").read_text())
prior = cfg["planet"]
o = cfg["obs"]
assert (
    o["aavso_num"],
    o["second_obs"],
    o["lat"],
    o["long"],
    o["elev"],
    o["filter"],
    o["filter_desc"],
    o["pixel_bin"],
    o["exposure"],
    o["wl_min"],
    o["wl_max"],
) == (
    os.environ["OBSERVER"],
    "MOBS",
    31.68,
    -110.88,
    1268,
    "CV",
    "MObs CV",
    "2x2",
    60,
    350,
    850,
)
assert not (o["flats"] or o["darks"] or o["biases"])
a = np.load(D / "apertures.npz")
f = np.load(D / "fit_arrays.npz")
post = np.load(D / "posterior.npz")["samples"]
fit = json.loads((D / "posterior_summary.json").read_text())
p = fit["params"]
e = fit["errors"]
bn = fit["bounds"]
sam = json.loads((D / "sampler.json").read_text())
assert sam["paramnames"] == ["rprs", "tmid", "inc", "a2"] and np.isfinite(post).all()
nat = np.loadtxt(next(P.glob("FinalLightCurve*.csv")), delimiter=",")
flags = pd.read_csv(next(P.glob("PlateStatus*.csv")))
assert not flags.iloc[:, 2:].values.any()
times = pd.read_csv(Q / "times.csv", float_precision="round_trip")
pl = pd.read_csv("solution/plates.csv")
t = a["times"]
X = a["airmass"]
n = len(t)
assert (
    n == 67
    and len(flags) == 67
    and np.all(np.diff(t) > 0)
    and f["goodmask"].all()
    and f["gi"].all()
)
np.testing.assert_allclose(t, nat[:, 0], atol=1e-9, rtol=0)
np.testing.assert_allclose(X, times.airmass_hdr, atol=1e-8)
np.testing.assert_allclose(t, times.bjd_tdb, atol=0.001 / 86400, rtol=0)
np.testing.assert_allclose(a["jd_times"], times.jd_utc, atol=0.001 / 86400, rtol=0)
np.testing.assert_allclose(nat[:, 2], f["data"] / f["airmass_model"])
np.testing.assert_allclose(nat[:, 3], f["dataerr"] / f["airmass_model"])
np.testing.assert_allclose(nat[:, 4], transit(t, p), atol=1e-10)
np.testing.assert_allclose(nat[:, 5], p["a1"] * np.exp(p["a2"] * X))
np.testing.assert_allclose(nat[:, 1], (t - p["tmid"]) / p["per"], atol=1e-8)
assert not list(D.rglob("*AAVSO*.txt"))
log = (D / "exotic.log").read_text()
res = re.findall(
    r"  rprs: ([-.\d]+)\n.*?  tmid: ([-.\d]+)\n.*?  inc: ([-.\d]+)\n.*?  a1: ([-.\d]+)\n.*?  a2: ([-.\d]+)\n.*?The Residual Standard Deviation is: ([-.\d]+)%",
    log,
)
grid = [("PSF", 0, 0, i) for i in range(1, 5)] + [
    ("aperture", r, w, i) for r in a["apers"] for w in a["annuli"] for i in range(5)
]
assert len(res) == len(grid) == 1904, (len(res), len(grid))
G = pd.DataFrame(grid, columns=["mode", "r", "dr", "comparison"])
G[["rprs", "tmid", "inc", "a1", "a2", "std_pct"]] = np.asarray(res, float)
G.to_csv(Q / "grid.csv", index=False)
winner = G.loc[G.std_pct.idxmin()]
assert (
    winner.comparison == 0
    and abs(winner.r - a["apers"][8]) < 1e-6
    and abs(winner.dr - a["annuli"][11]) < 1e-6
)
print(G.loc[G.groupby("comparison").std_pct.idxmin()].to_string(index=False))
# Error reconstruction: log retains preliminary LM values to 6 decimals. Verify OOT definition, A1 exp(A2 X), and normalisation.
pre = dict(p, **{k: winner[k] for k in ("rprs", "tmid", "inc", "a1", "a2")})
oot = transit(t, pre) == 1
raw = a["target"][:, 8, 11]
atm = pre["a1"] * np.exp(pre["a2"] * X)
scale = np.median(raw[oot])
err = np.std((raw / atm)[oot]) * atm / scale
np.testing.assert_allclose(raw / scale, f["data"], rtol=1e-8, atol=1e-9)
np.testing.assert_allclose(err, f["dataerr"], rtol=1.0e-4, atol=1e-8)
# Arrival times, geometry and nominal independent-propagation timing uncertainty
seq = int(np.rint((t.mean() - prior["midT"]) / p["per"]))
tc = prior["midT"] + seq * p["per"]
tt = (t - tc) * 1440


def duration(k, i):
    b = p["ars"] * np.cos(np.radians(i))
    return (
        1440
        * p["per"]
        / np.pi
        * np.arcsin(
            np.sqrt(np.maximum(0, (1 + k) ** 2 - b * b))
            / (p["ars"] * np.sin(np.radians(i)))
        )
    )


dur = duration(prior["rprs"], prior["inc"])


def utc(b):
    return Time(np.interp(b, t, a["jd_times"]), format="jd", scale="utc").isot


def phases(T, L):
    return np.where(t < T - L / 2880, "pre", np.where(t > T + L / 2880, "post", "in"))


ts = times.copy()
ts["offset_min"] = tt
ts["predicted"] = phases(tc, dur)
ts["fitted"] = phases(p["tmid"], duration(p["rprs"], p["inc"]))
ts["exotic_bjd_tdb"] = t
ts["exotic_minus_astropy_ms"] = (t - ts.bjd_tdb) * 86400000
ts["prelim_oot"] = oot
ts["used"] = True
ts["excluded_reason"] = ""
ts["raw_norm"] = f["data"]
ts["raw_norm_err"] = f["dataerr"]
ts["airmass_factor"] = nat[:, 5]
ts["flux"] = nat[:, 2]
ts["error"] = nat[:, 3]
ts["model"] = nat[:, 4]
ts["residual"] = nat[:, 2] - nat[:, 4]
ts["z"] = ts.residual / ts.error
stars = pd.read_csv(Q / "selection.csv", dtype={"id": str})
mm = pd.read_csv("solution/matches.csv", dtype={"source_id": str})
field = pd.read_csv("solution/field.csv", dtype={"source_id": str}).set_index(
    "source_id"
)
gpos = field.loc[stars.id, ["ra_obs", "dec_obs"]].values
pix = np.array(
    [
        WCS(fits.Header.fromtextfile(f"solution/{i:03}.hdr")).all_world2pix(gpos, 0)
        for i in range(1, 68)
    ]
)
tracking = []
star_rows = []
for j, sid in enumerate(stars.id):
    z = "target" if j == 0 else f"comp{j}"
    m = mm[mm.source_id == sid].sort_values("frame").copy()
    assert len(m) == 67 and not m.fit.any()
    np.testing.assert_allclose(m[["xp", "yp"]], pix[:, j, :], atol=1e-6)
    cen = a["psf_" + z][:, :2]
    off = np.linalg.norm(cen - pix[:, j, :], axis=1)
    ts[z + "_ADU"] = a[z][:, 8, 11]
    ts[z + "_bg"] = a[z + "_bg"][:, 8, 11]
    ts[z + "_offset_px"] = off
    m["label"] = z
    m["x_exotic"] = cen[:, 0]
    m["y_exotic"] = cen[:, 1]
    m["exotic_wcs_px"] = off
    tracking.append(m)
    dist = np.linalg.norm(
        field[["u", "v"]].values - field.loc[sid, ["u", "v"]].values.astype(float),
        axis=1,
    )
    ind = np.argsort(dist)[1]
    nei = field.iloc[ind]
    star_rows.append(
        dict(
            label=z,
            source_id=sid,
            ra_2016=field.ra[sid],
            dec_2016=field.dec[sid],
            var_flag=field.phot_variable_flag[sid],
            RA2011=gpos[j, 0],
            Dec2011=gpos[j, 1],
            x=m.x.iloc[0],
            y=m.y.iloc[0],
            max_ADU=stars.peak[j],
            nearest_id=field.index[ind],
            sep_arcsec=dist[ind] * 5.23,
            deltaG=nei.phot_g_mean_mag - field.phot_g_mean_mag[sid],
            median_sep_wcs_px=m.residual_px.median(),
            med_exotic_wcs_px=np.median(off),
            max_exotic_wcs_px=np.max(off),
        )
    )
pd.DataFrame(star_rows).to_csv(Q / "stars.csv", index=False)
pd.concat(tracking).to_csv(Q / "tracking.csv", index=False)
ts.to_csv(Q / "measurements.csv", index=False)


# Comparison checks with no use of fitted target parameters. Remove just an exponential extinction trend from each ratio.
def ratio(y):
    b, c = np.polyfit(X, np.log(y), 1)
    return b, 100 * (y / np.exp(c + b * X) - 1)


refs = np.stack([ts[f"comp{i}_ADU"] for i in range(1, 5)])
pairs = []
ctrl = pd.DataFrame({"frame": ts.frame})
for j in range(4):
    for k in [*range(j + 1, 4), 4]:
        denominator = (
            refs[k] if k < 4 else np.exp(np.mean(np.log(np.delete(refs, j, 0)), axis=0))
        )
        nm = f"K{j + 1}/" + (f"K{k + 1}" if k != 4 else "others")
        b, r = ratio(refs[j] / denominator)
        pairs.append(
            dict(
                pair=nm,
                slope=b,
                sd_pct=r.std(),
                mad_scale_pct=1.4826 * np.median(abs(r - np.median(r))),
                max_abs_pct=abs(r).max(),
                lag1=np.corrcoef(r[:-1], r[1:])[0, 1],
            )
        )
        ctrl[nm] = r
pd.DataFrame(pairs).to_csv(Q / "comparisons.csv", index=False)
ctrl.to_csv(Q / "controls.csv", index=False)
# Residual time dependence; bins begin at the first image. Truncate only trailing incomplete bins for this statistic.
r = ts.residual.values
beta = []
for k in [2, 3, 4, 5, 6, 8, 10]:
    m = n // k
    b = r[: m * k].reshape(m, k).mean(axis=1)
    expected = r.std() / np.sqrt(k) * np.sqrt(m / (m - 1))
    beta.append(
        dict(
            points=k,
            nominal_min=3 * k,
            bins=m,
            sd_pct=100 * b.std(),
            expected_pct=100 * expected,
            beta=b.std() / expected,
        )
    )
pd.DataFrame(beta).to_csv(Q / "red_noise.csv", index=False)
corr = []
for label, v in dict(
    time=t,
    airmass=X,
    sky=ts.target_bg,
    centroid_x=pl.target_x,
    centroid_y=pl.target_y,
    offset=ts.target_offset_px,
    seeing=np.mean(a["psf_target"][:, 3:5], axis=1),
).items():
    for subset, mask in [
        ("all", np.ones(n, bool)),
        ("oot", ts.predicted.values != "in"),
    ]:
        corr.append(
            dict(
                variable=label,
                subset=subset,
                spearman=spearmanr(np.asarray(v)[mask], r[mask]).statistic,
            )
        )
pd.DataFrame(corr).to_csv(Q / "residual_correlations.csv", index=False)
# Posterior samples keep radius/inclination covariance. Depth in native JSON is area ratio.
k, ttc, inc, a2 = post.T
postdur = duration(k, inc)
b = p["ars"] * np.cos(np.radians(inc))
samples = pd.DataFrame(
    dict(
        rprs=k,
        tmid=ttc,
        oc_min=(ttc - tc) * 1440,
        inc=inc,
        a2=a2,
        area_pct=100 * k * k,
        impact=b,
        duration_min=postdur,
    )
)
samples.quantile([0.025, 0.16, 0.5, 0.84, 0.975]).to_csv(Q / "quantiles.csv")
samples.corr().to_csv(Q / "covariation.csv")


def stat(v):
    return [float(x) for x in (np.min(v), np.median(v), np.max(v))]


def counts(c):
    return {k: int(sum(c == k)) for k in ("pre", "in", "post")}


dense = np.linspace(tc - 0.08, tc + 0.08, 1500)
ref = dict(p, tmid=tc, inc=prior["inc"], rprs=prior["rprs"])
metrics = dict(
    n=n,
    kept=n,
    epw_id=pd.read_csv(Q / "headers.csv").EPW_MD5.dropna().unique().tolist(),
    num_fit_grid=len(G),
    epoch=seq,
    expected_bjd=tc,
    expected_time=utc(tc),
    ephem_sigma_s=np.hypot(prior["midTUnc"], seq * prior["pPerUnc"]) * 86400,
    predicted_duration_min=dur,
    expected_counts=counts(ts.predicted),
    observed_model_counts=counts(ts.fitted),
    expected_t1=utc(tc - dur / 2880),
    expected_t4=utc(tc + dur / 2880),
    pre_post_min=[-tt[0] - dur / 2, tt[-1] - dur / 2],
    cadence_sec=stat(np.diff(a["jd_times"]) * 86400),
    time_delta_ms=stat(ts.exotic_minus_astropy_ms),
    jd_max_ms=abs(a["jd_times"] - ts.jd_utc).max() * 86400000,
    max_alt_diff_deg=abs(ts.alt_calc - ts.alt_hdr).max(),
    max_am_diff=abs(ts.airmass_calc - X).max(),
    time_correction_s=stat(ts.delta_s),
    fit_utc=utc(p["tmid"]),
    oc_min=(p["tmid"] - tc) * 1440,
    sigma_min=e["tmid"] * 1440,
    drop_observed_model_pct=100 * (1 - nat[:, 4].min()),
    drop_dense_pct=100 * (1 - transit(dense, p).min()),
    drop_expected_pct=100 * (1 - transit(dense, ref).min()),
    depth_geom_pct=100 * p["rprs"] ** 2,
    depth_geom_err_pct=200 * p["rprs"] * e["rprs"],
    duration_native_sd_min=1440 * f["durs"].std(),
    duration_native_min=1440 * f["durs"].mean(),
    duration_best_min=duration(p["rprs"], p["inc"]),
    post_grazing_fraction=np.mean(b > 1 - k),
    post_corr_r_i=np.corrcoef(k, inc)[0, 1],
    posterior_top5pct_rprs=np.mean(k > 0.95 * bn["rprs"][1]),
    t_upper5pct=np.mean(ttc > bn["tmid"][1] - 0.05 * np.ptp(bn["tmid"])),
    fitted_b=p["ars"] * np.cos(np.radians(p["inc"])),
    max_error_reconstruction_rel=np.max(abs(err / f["dataerr"] - 1)),
    oot_count=int(oot.sum()),
    scatter_native_pct=100 * f["residuals"].std() / np.median(f["data"]),
    resid_sd_pct=100 * r.std(),
    rms_pct=100 * np.sqrt(np.mean(r * r)),
    err_pct=stat(nat[:, 3] * 100),
    chi2red=np.sum(ts.z**2) / (n - 5),
    max_abs_z=max(abs(ts.z)),
    max_z_frame=int(ts.frame[abs(ts.z).idxmax()]),
    lag1=np.corrcoef(r[1:], r[:-1])[0, 1],
    sky=stat(pl.sky),
    dx=np.ptp(pl.target_x),
    dy=np.ptp(pl.target_y),
    transit_median_pct=100 * np.median(ts.flux[ts.predicted == "in"]),
    oot_median_pct=100 * np.median(ts.flux[ts.predicted != "in"]),
    centroid_offset_px=stat(ts.target_offset_px),
    aper_adu=stat(raw),
    airmass_extinction_factor=f["airmass_model"][-1] / f["airmass_model"][0],
    scatter_high_pct=100 * r[ts.alt_hdr >= 20].std(),
    scatter_low_pct=100 * r[ts.alt_hdr < 20].std(),
)
text = json.dumps(metrics, indent=2, ensure_ascii=False, allow_nan=False)
(Q / "metrics.json").write_text(text)
print(text)
