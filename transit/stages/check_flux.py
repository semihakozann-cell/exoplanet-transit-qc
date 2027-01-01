"""Aperture robustness and comparison controls at pre-defined phases. No transit model fit."""

import numpy as np
import pandas as pd

d = pd.read_csv("qa/measurements.csv")
x = d.airmass_hdr.to_numpy()
t = d.offset_min.to_numpy()
core = abs(t) <= 18
side = abs(t) >= 45
sel = np.column_stack(
    [d[k + "_ADU"] for k in ["target", "comp1", "comp2", "comp3", "comp4"]]
)
gmean = lambda x: np.exp(np.log(x).mean(axis=1))
out = []


def check(name, y):
    atm = np.exp(np.polyval(np.polyfit(x[side], np.log(y[side]), 1), x))
    z = 100 * (y / atm - 1)
    out.append(
        dict(
            case=name,
            n_core=int(core.sum()),
            n_oot=int(side.sum()),
            mean_core_pct=z[core].mean(),
            median_core_pct=np.median(z[core]),
            sd_oot_pct=z[side].std(),
            pre_mean_pct=z[side & (t < 0)].mean(),
            post_mean_pct=z[side & (t > 0)].mean(),
        )
    )


check("target", sel[:, 0])
for j in range(1, 5):
    check("target/K%d" % j, sel[:, 0] / sel[:, j])
    check("K%d/others" % j, sel[:, j] / gmean(np.delete(sel, [0, j], axis=1)))
check("target/all", sel[:, 0] / gmean(sel[:, 1:]))
df = pd.DataFrame(out)
df.to_csv("qa/windows.csv", index=False)
print(df.round(3).to_string(index=False))
