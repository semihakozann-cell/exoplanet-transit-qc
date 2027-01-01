import os

"""TrES-3. Local TAN plates in original 0-based x,y. No image uploaded."""
import hashlib
from pathlib import Path

import astroalign as aa
import astropy.units as u
import numpy as np
import pandas as pd
import sep
from astropy.coordinates import AltAz, EarthLocation, SkyCoord
from astropy.io import fits
from astropy.time import Time
from astropy.utils import iers
from astropy.wcs import WCS
from scipy.spatial import cKDTree

iers.conf.auto_download = False
D = Path("run_001")
out = Path("solution")
out.mkdir(exist_ok=True)
inv = pd.read_csv(D / "inventory.csv")
s = inv[inv.kind == "science"].reset_index(drop=True)
g = (
    pd.read_csv("sources/gaia.csv", dtype={"source_id": str})
    .sort_values("phot_g_mean_mag")
    .reset_index(drop=True)
)
assert set(g.source_id) == set(
    pd.read_csv("sources/irsa.csv", dtype={"source_id": str}).source_id
)
tid = "4609131509318715136"
it = g.index[g.source_id == tid][0]
ps = pd.read_csv("sources/nea_ps.csv")
p = ps.loc[ps.default_flag == 1].iloc[0]
center = SkyCoord(p.ra * u.deg, p.dec * u.deg)
t = Time(
    pd.to_datetime(s.mid_utc).dt.tz_localize(None).to_numpy(),
    format="datetime64",
    scale="utc",
    location=EarthLocation.from_geodetic(-110.88 * u.deg, 31.68 * u.deg, 1268 * u.m),
)
epoch = t[0].jyear
g["ra_obs"] = g.ra + (epoch - 2016) * g.pmra.fillna(0) / 3.6e6 / np.cos(
    np.deg2rad(g.dec)
)
g["dec_obs"] = g.dec + (epoch - 2016) * g.pmdec.fillna(0) / 3.6e6
scale = 5.23 / 3600.0


def wcs(crpix, cd):
    w = WCS(naxis=2)
    w.wcs.ctype = ["RA---TAN", "DEC--TAN"]
    w.wcs.crval = [p.ra, p.dec]
    w.wcs.crpix = crpix
    w.wcs.cd = cd
    return w


uv = wcs([1, 1], np.diag([-scale, scale])).all_world2pix(
    g[["ra_obs", "dec_obs"]].values, 0
)
g["u"], g["v"] = uv.T
g.to_csv(out / "field.csv", index=False)
mag = g.phot_g_mean_mag.values
alt = center.transform_to(AltAz(obstime=t, location=t.location))
bjd = (t.tdb + t.light_travel_time(center)).jd
tm = pd.DataFrame(
    dict(
        frame=np.arange(1, len(s) + 1),
        mid_utc=s.mid_utc,
        jd_utc=t.utc.jd,
        bjd_tdb=bjd,
        delta_s=(bjd - t.utc.jd) * 86400,
        alt_hdr=s.altitude_deg,
        alt_calc=alt.alt.deg,
        airmass_hdr=1 / np.sin(np.deg2rad(s.altitude_deg)),
        airmass_calc=alt.secz.value,
    )
)
tm.to_csv("qa/times.csv", index=False)
ep = []
for _, r in ps[ps.pl_tsystemref == "BJD-TDB"].iterrows():
    n = round((np.median(bjd) - r.pl_tranmid) / r.pl_orbper)
    tc = r.pl_tranmid + n * r.pl_orbper
    ep.append(
        dict(
            ref=r.pl_refname,
            epoch=n,
            bjd_tdb=tc,
            sigma_indep_s=np.hypot(r.pl_tranmiderr1, n * r.pl_orbpererr1) * 86400,
            utc_approx=Time(np.interp(tc, bjd, t.utc.jd), format="jd").isot,
        )
    )
pd.DataFrame(ep).to_csv("qa/ephemerides.csv", index=False)
print("times", tm.iloc[[0, -1]], pd.DataFrame(ep).iloc[:, 1:], flush=True)
headers = []
results = []
matches = []
for i, r in inv.iterrows():
    f = D / r.kind / r.file
    assert hashlib.sha256(f.read_bytes()).hexdigest() == r.sha256_fits
    with fits.open(f) as hd:
        hd.verify("exception")
        h = hd[0].header
        a = hd[0].data.astype(float)
    assert (
        a.shape == (500, 650)
        and np.isfinite(a).all()
        and h["EXPTIME"] == 60
        and pd.Timestamp(h["UT-OBS"])
        == pd.Timestamp(h["DATE-OBS"])
        == pd.Timestamp(r.start_utc)
    )
    headers.append(
        dict(
            file=r.file,
            **{
                k: h.get(k)
                for k in "OBSID TELESCOP OBSERVAT CREATOR OBJECT INSTRUME CAMTEMP TELTEMP FILTER IM_SCALE CAMSTAT LATITUDE LONGITUD EXPTIME EPW_MD5 UT-OBS DATE-OBS DATE-END MJD-OBS LST-OBS HA TELALT".split()
            },
            n4095=(a >= 4095).sum(),
            elapsed=(
                pd.Timestamp(h["DATE-END"]) - pd.Timestamp(h["DATE-OBS"])
            ).total_seconds(),
        )
    )
    if r.kind != "science":
        continue
    assert (
        h["EPW_MD5"] == os.environ["OBSERVATION"]
        and h["TELESCOP"] == "Cecilia"
        and h["FILTER"] == "Clear"
    )
    no = len(results) + 1
    bg = sep.Background(a)
    d = sep.extract(a - bg.back(), 6, err=bg.globalrms, minarea=6)
    d = d[np.argsort(-d["flux"])]
    d = d[(d["b"] > 0.65) & (d["a"] < 5.0)]
    x = np.c_[d["x"], d["y"]]
    tree = cKDTree(x)
    if no == 1:
        for parity in [1, -1]:
            try:
                z = uv * [1, parity]
                tr, _ = aa.find_transform(z[:90], x[:65], max_control_points=90)
                pred = tr(z)
                print("seed", parity, tr.params, (tree.query(pred[:220])[0] < 3).sum())
                if (tree.query(pred[:220])[0] < 3).sum() > 32:
                    break
            except aa.MaxIterError:
                pass
        else:
            raise RuntimeError("no plate")
        xp0 = x.copy()
        seed = pred.copy()
    else:
        tr, _ = aa.find_transform(xp0[:60], x[:60], max_control_points=60)
        pred = tr(seed)
    for lim in [3, 2, 1.2, 0.85, 0.65, 0.6]:
        dist, idt = tree.query(pred)
        # reciprocal match, exclude target, bright stars and saturated stars from plate
        ok = (
            (dist < lim)
            & (mag < 14.7)
            & (mag > 12.35)
            & (d["peak"][idt] < 3200)
            & (d["flag"][idt] == 0)
            & (cKDTree(pred).query(x)[1][idt] == np.arange(len(g)))
        )
        assert ok.sum() >= 18, (no, lim, ok.sum())
        A = np.linalg.lstsq(np.c_[uv[ok], np.ones(ok.sum())], x[idt[ok]], rcond=None)[0]
        pred = uv @ A[:2] + A[2]
    cd = np.diag([-scale, scale]) @ np.linalg.inv(A[:2].T)
    w = wcs(A[2] + 1, cd)
    assert (
        np.max(np.abs(w.all_world2pix(g[["ra_obs", "dec_obs"]].values, 0) - pred))
        < 1e-6
    )
    w.to_header().totextfile(out / f"{no:03}.hdr", overwrite=True)
    dist, idt = tree.query(pred)
    valid = (
        (dist < 1.5)
        & (mag < 15.5)
        & (cKDTree(pred).query(x)[1][idt] == np.arange(len(g)))
    )
    assert valid[it], (no, dist[it])
    rms = np.sqrt(np.mean(dist[ok] ** 2))
    hold = valid & (mag <= 12.35) & (mag > 10.5)
    results.append(
        dict(
            frame=no,
            nstars=len(d),
            fit=ok.sum(),
            rms_px=rms,
            scale=3600 * np.sqrt(abs(np.linalg.det(cd))),
            holdout=hold.sum(),
            holdout_rms_px=np.sqrt(np.mean(dist[hold] ** 2)),
            target_x=x[idt[it], 0],
            target_y=x[idt[it], 1],
            target_error_px=dist[it],
            peak=d["peak"][idt[it]],
            sky=bg.globalback,
            sky_rms=bg.globalrms,
        )
    )
    for k in np.where(valid)[0]:
        j = idt[k]
        matches.append(
            dict(
                frame=no,
                source_id=g.source_id[k],
                fit=ok[k],
                residual_px=dist[k],
                xp=pred[k, 0],
                yp=pred[k, 1],
                **{c: d[c][j] for c in ("x", "y", "a", "b", "peak", "flux", "flag")},
            )
        )
    if no in [1, 34, 67]:
        print(results[-1], flush=True)
pd.DataFrame(results).to_csv(out / "plates.csv", index=False)
pd.DataFrame(matches).to_csv(out / "matches.csv", index=False)
pd.DataFrame(headers).to_csv("qa/headers.csv", index=False)
print(pd.DataFrame(results).describe().T)
