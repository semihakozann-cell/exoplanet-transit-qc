"""Read frozen EXOTIC files. No interpolation, refitting or frame rejection."""

import argparse
import csv
import json

import matplotlib.pyplot as plt
import numpy as np
from inkpaper import PALETTE, paper, save, tone
from matplotlib.ticker import FuncFormatter, MultipleLocator

from .integrity import require, separate, verify

CASES = (
    "primary",
    "repeat",
    "alt20",
    "alt25",
    "wide",
    "K1",
    "K2",
    "K3",
    "K4",
    "ap_small",
    "ap_large",
    "ann_small",
    "ann_large",
)
LABELS = (
    "Primary fit",
    "Repeat",
    "Altitude ≥ 20°",
    "Altitude ≥ 25°",
    "Wider bounds",
    "Reference K1",
    "Reference K2",
    "Reference K3",
    "Reference K4",
    "Aperture 2.89 px",
    "Aperture 4.06 px",
    "Annulus 7.91 px",
    "Annulus 14.34 px",
)
DECIMAL = FuncFormatter(lambda x, _: f"{x:g}".replace("-", "−"))


def read(source):
    run = source / "run_001"
    qa = source / "qa"
    metrics = json.loads((qa / "metrics.json").read_text())
    t0 = metrics["expected_bjd"]
    (native,) = (run / "products/temp").glob("FinalLightCurve*.csv")
    a = np.loadtxt(native, delimiter=",")
    require(
        a.shape == (67, 6)
        and np.isfinite(a).all()
        and (np.diff(a[:, 0]) > 0).all()
        and (a[:, 3] > 0).all(),
        "Unexpected EXOTIC curve",
    )
    obs = np.genfromtxt(
        qa / "measurements.csv",
        names=True,
        delimiter=",",
        usecols=(5, 9, 12, 20, 21, 22, 23),
    )
    for col, name in [(0, "exotic_bjd_tdb"), (2, "flux"), (3, "error"), (4, "model")]:
        np.testing.assert_allclose(a[:, col], obs[name], rtol=0, atol=1e-9)
    np.testing.assert_allclose(a[:, 2] - a[:, 4], obs["residual"], rtol=0, atol=1e-12)
    np.testing.assert_allclose(
        (a[:, 0] - t0) * 1440, obs["offset_min"], rtol=0, atol=1e-5
    )
    require(np.isfinite(obs["alt_hdr"]).all(), "Missing height")
    with (qa / "intervals.csv").open() as stream:
        table = list(csv.DictReader(stream))
    require(tuple(row["case"] for row in table) == CASES, "Case labels changed")
    bands = np.array(
        [
            [float(row[c]) for c in ("oc16", "oc50", "oc84", "k16", "k50", "k84")]
            for row in table
        ]
    ).reshape(len(CASES), 2, 3)
    for i, case in enumerate(CASES):
        file = run / "posterior.npz" if i == 0 else qa / "tests" / (case + ".npz")
        with np.load(file, allow_pickle=False) as data:
            samples = data["samples"]
        q = np.quantile(
            [(samples[:, 1] - t0) * 1440, samples[:, 0]], [0.16, 0.5, 0.84], axis=1
        )
        np.testing.assert_allclose(bands[i], q.T, rtol=0, atol=1e-9)
    return obs, bands


def curve(obs, mono):
    fig, (a, b) = plt.subplots(2, 1, sharex=True, height_ratios=[2, 1])
    x = obs["offset_min"]
    high = obs["alt_hdr"] >= 20
    for ax, y in ((a, obs["flux"]), (b, obs["residual"] * 100)):
        for flag, key, marker, label in (
            (high, "jade", "o", "Altitude ≥ 20°"),
            (~high, "amber", "^", "Altitude < 20°"),
        ):
            fill = (tone(mono) if key == "jade" else "white") if mono else PALETTE[key]
            ax.errorbar(
                x[flag],
                y[flag],
                yerr=obs["error"][flag] * (100 if ax is b else 1),
                fmt=marker,
                label=label,
                color=tone(mono),
                ecolor=tone(mono),
                elinewidth=0.6,
                ms=4.1 if key == "jade" else 5,
                markerfacecolor=fill,
                capsize=0,
                markeredgewidth=0.55,
                zorder=3,
                linestyle="none",
            )
        ax.yaxis.set_major_formatter(DECIMAL)
        ax.grid(axis="y")
        ax.set_xlim(-105, 105)
    a.plot(
        x,
        obs["model"],
        lw=1.8,
        color=tone(mono) if mono else PALETTE["brick"],
        marker="None",
        ls="--" if mono else "-",
        label="EXOTIC model",
        zorder=4,
    )
    a.set_title("TrES-3 b   /   14 October 2011", loc="left", pad=9)
    a.set_title("67 frames  ·  60 s", loc="right", size=8, weight="normal", pad=9)
    a.set_ylabel("Relative flux")
    a.margins(y=0.105)
    a.set_yticks([0.94, 0.96, 0.98, 1.0, 1.02, 1.04])
    h, labels = a.get_legend_handles_labels()
    a.legend(
        h,
        labels,
        loc="lower center",
        bbox_to_anchor=(0.50, 0.018),
        ncols=3,
        columnspacing=1.3,
        handletextpad=0.5,
    )
    a.set_ylim(a.get_ylim()[0] - 0.018, a.get_ylim()[1])
    b.axhline(
        0, color=tone(mono) if mono else PALETTE["plum"], lw=1.1, ls="--", marker="None"
    )
    b.set_ylabel("Residual (%)")
    b.set_xlabel("Time from predicted mid-transit (min)")
    b.set_xticks(range(-90, 100, 30))
    b.set_ylim(-5.5, 5.5)
    b.set_yticks([-4, -2, 0, 2, 4])
    fig.supxlabel(
        "t = 0   ·   2455848.68628344 BJD (TDB)      /      Bars show EXOTIC flux uncertainties.",
        size=8,
    )
    return fig


def robustness(bands, mono):
    fig, axes = plt.subplots(1, 2, sharey=True)
    for j, ax in enumerate(axes):
        ax.set_title(("O − C  (min)", "Radius ratio  $R_p/R_\\star$")[j])
        for i, (lo, v, hi) in enumerate(bands[:, j]):
            key, marker = (
                ("jade", "D")
                if i == 0
                else ("brick", "s")
                if i == 4
                else ("plum", "^")
                if 5 <= i <= 8
                else ("ink", "o")
            )
            color = tone(mono) if mono else PALETTE[key]
            ax.errorbar(
                v,
                i,
                xerr=[[v - lo], [hi - v]],
                fmt=marker,
                color=color,
                mfc="white" if mono and i else color,
                ms=5.2 if i in (0, 4) else 4.3,
                elinewidth=1.25 if i in (0, 4) else 0.95,
                capsize=2,
                ls="none",
            )
        ax.set_yticks(range(len(LABELS)), LABELS)
        ax.tick_params(axis="y", length=0, pad=8)
        ax.set_ylim(len(LABELS) - 0.45, -0.65)
        ax.xaxis.set_major_formatter(DECIMAL)
        ax.grid(axis="x")
        ax.spines["left"].set_visible(False)
        for y in (4.5, 8.5):
            ax.axhline(y, ls=":", lw=0.6, marker="None", color=tone(mono), alpha=0.45)
    axes[0].axvline(0, lw=0.9, ls="--", color=tone(mono), marker="None")
    axes[0].xaxis.set_major_locator(MultipleLocator(2))
    axes[1].xaxis.set_major_locator(MultipleLocator(0.04))
    fig.suptitle(
        "TrES-3 b   /   Sensitivity to photometry and fit settings",
        x=0.015,
        ha="left",
        size=11,
        weight="semibold",
    )
    fig.supxlabel("Posterior medians with 16th to 84th percentile intervals", size=8)
    return fig


def main(source, output):
    src, out = separate(source, output)
    n = verify(src)
    obs, bands = read(src)
    out.mkdir(mode=0o700, parents=True)
    for mono in (False, True):
        for name, function, data, height in (
            ("transit", curve, obs, 125),
            ("sensitivity", robustness, bands, 134),
        ):
            with paper(mono=mono, height_mm=height):
                fig = function(data, mono)
                save(fig, out / (name + ("-mono" if mono else "")))
                plt.close(fig)
    require(verify(src) == n, "Source changed")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source")
    ap.add_argument("output")
    args = ap.parse_args()
    main(args.source, args.output)
