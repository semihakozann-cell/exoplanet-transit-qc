"""Equal-tail intervals directly from the original sampler column order."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

qa = Path("qa")
epoch = json.loads((qa / "metrics.json").read_text())["expected_bjd"]
rows = []
cases = ["primary"] + pd.read_csv(qa / "sensitivity.csv").case.tolist()
for name in cases:
    path = (
        Path("run_001/posterior.npz")
        if name == "primary"
        else qa / "tests" / (name + ".npz")
    )
    with np.load(path, allow_pickle=False) as archive:
        samples = archive["samples"]
    assert samples.shape[1] == 4 and np.isfinite(samples).all()
    q = [0.16, 0.50, 0.84]
    rows.append(
        [
            name,
            *np.quantile((samples[:, 1] - epoch) * 1440, q),
            *np.quantile(samples[:, 0], q),
        ]
    )
pd.DataFrame(rows, columns="case oc16 oc50 oc84 k16 k50 k84".split()).to_csv(
    qa / "intervals.csv", index=False
)
