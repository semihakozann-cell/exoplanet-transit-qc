import numpy as np
import pandas as pd
from astropy.io import fits
from scipy.spatial import cKDTree

g = pd.read_csv("solution/field.csv", dtype={"source_id": str}).set_index("source_id")
mat = pd.read_csv("solution/matches.csv", dtype={"source_id": str})
s = pd.read_csv("run_001/inventory.csv").query("kind=='science'")
a = np.stack([fits.getdata("run_001/science/" + f) for f in s.file])
xy = g[["u", "v"]].values
kdt = cKDTree(xy)
tgt = "4609131509318715136"
rows = []
for sid, m in mat.groupby("source_id"):
    if len(m) != 67 or g.loc[sid, "phot_g_mean_mag"] > 12.8:
        continue
    pos = m[["x", "y"]].values
    x, y = pos[0]
    j = g.index.get_loc(sid)
    dist, nn = kdt.query(xy[j], k=30)
    flux = 10 ** (-0.4 * (g.phot_g_mean_mag.values[nn] - g.phot_g_mean_mag.values[j]))
    edge = np.min([pos.min(), (np.array([649, 499]) - pos).min()])
    if edge < 10:
        continue
    localmax = [
        np.max(im[round(iy) - 3 : round(iy) + 4, round(ix) - 3 : round(ix) + 4])
        for im, (ix, iy) in zip(a, pos)
    ]
    rows.append(
        dict(
            id=sid,
            x=x,
            y=y,
            G=g.phot_g_mean_mag[sid],
            color=g.bp_rp[sid],
            ruwe=g.ruwe[sid],
            var=g.phot_variable_flag[sid] == "VARIABLE",
            edge=edge,
            peak=max(localmax),
            neighbor_px=dist[1],
            blend5_pct=100 * sum(flux[1:][dist[1:] < 5]),
            blend8_pct=100 * sum(flux[1:][dist[1:] < 8]),
            res_max=m.residual_px.max(),
            flag=m.flag.max(),
            flux=m.flux.median(),
        )
    )
df = pd.DataFrame(rows).sort_values("G")
df.to_csv("qa/candidates.csv", index=False)
print(df[(df.peak < 3800) & (df.edge > 23)].round(2).to_string(index=False))
print(pd.read_csv("solution/plates.csv").describe().T[["min", "50%", "max"]])
print(
    pd.read_csv("qa/headers.csv")
    .groupby("TELESCOP")
    .agg(
        {"CAMTEMP": ["min", "max"], "elapsed": ["min", "max"], "n4095": ["min", "max"]}
    )
)
