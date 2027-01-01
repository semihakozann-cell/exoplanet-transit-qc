"""Local TrES-3 b replay. Never execute programs supplied in an input archive."""

import argparse
import csv
import gzip
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from .integrity import ROOT, digest, require, separate, verify

STAGES = ROOT / "transit/stages"
TABLES = (
    "solution/plates.csv",
    "qa/times.csv",
    "qa/selection.csv",
    "qa/measurements.csv",
    "qa/intervals.csv",
    "qa/windows.csv",
    "qa/quantiles.csv",
    "qa/grid.csv",
    "qa/sensitivity.csv",
)


def unpack(src, dst):
    """Match inventory by decoded FITS hash. Never trust ZIP member paths."""
    config = json.loads((src / "run_001/summary.json").read_text())
    (archive,) = [
        p
        for p in (src / "raw").glob("*.zip")
        if digest(p) == config["input_zip_sha256"]
    ]
    with (src / "run_001/inventory.csv").open() as handle:
        rows = list(csv.DictReader(handle))
    records = {r["sha256_fits"]: r for r in rows}
    require(
        len(records) == len(rows) == 69
        and sum(r["kind"] == "science" for r in rows) == 67,
        "Inventory mismatch",
    )
    with zipfile.ZipFile(archive) as z:
        for item in z.infolist():
            if not item.filename.lower().endswith((".fits.gz", ".fits")):
                continue
            require(item.file_size < 2_000_000, "Unexpected member size")
            data = z.read(item)
            if item.filename.lower().endswith(".gz"):
                with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
                    data = stream.read(2_000_000)
            require(len(data) < 2_000_000, "Unexpected raster size")
            row = records.pop(hashlib.sha256(data).hexdigest())
            kind, name = row["kind"], row["file"]
            require(
                kind in ("science", "darks")
                and name == Path(name).name
                and name.lower().endswith(".fits"),
                "Invalid frame name",
            )
            with (dst / "run_001" / kind / name).open("xb") as out:
                out.write(data)
    require(not records, "Incomplete FITS extraction")


def compare(src, dst, mode):
    import pandas as pd

    differences = {}
    for name in TABLES:
        ref, new = (
            pd.read_csv(p / name, float_precision="round_trip") for p in (src, dst)
        )
        require(
            ref.shape == new.shape and list(ref) == list(new), "Table structure changed"
        )
        if mode == "check" or name in TABLES[:3]:
            pd.testing.assert_frame_equal(
                ref, new, check_exact=False, atol=1e-6, rtol=0
            )
        numeric = list(ref.select_dtypes(include="number"))
        differences[name] = (
            (ref[numeric] - new[numeric]).abs().max().fillna(0).to_dict()
        )
    return differences


def replay(src, dst, mode):
    require(sys.flags.optimize == 0, "Python assertions must be enabled")
    src, dst = separate(src, dst)
    count = verify(src)
    decision = json.loads((src / "KARAR.json").read_text())
    require(
        decision["target"] == "TrES-3 b"
        and decision["observer"]
        and decision["epw_md5"],
        "Wrong dataset",
    )
    dst.mkdir(mode=0o700, parents=True)
    run = dst / "run_001"
    for path in (
        "run_001/science",
        "run_001/darks",
        "run_001/products/temp",
        "sources",
        "solution",
        "qa",
        "logs",
        ".cache/runtime",
    ):
        (dst / path).mkdir(parents=True)
    env = {
        **os.environ,
        "OBSERVER": decision["observer"],
        "OBSERVATION": decision["epw_md5"],
        "MPLBACKEND": "Agg",
        "PYTHONHASHSEED": "0",
        "OPENBLAS_NUM_THREADS": "1",
        "OMP_NUM_THREADS": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONNOUSERSITE": "1",
        "MPLCONFIGDIR": str(dst / ".cache/mpl"),
        "XDG_CACHE_HOME": str(dst / ".cache"),
        "LDTK_ROOT": str(dst / ".cache/runtime/.ldtk"),
        "HOME": str(dst / ".cache/runtime"),
    }
    for key in ("PYTHONOPTIMIZE", "PYTHONPATH"):
        env.pop(key, None)

    def copy(name):
        shutil.copyfile(src / name, dst / name)

    def stage(name, cwd=dst):
        print(name, flush=True)
        with (dst / "logs" / (name + ".log")).open("wb") as log:
            subprocess.run(
                [sys.executable, "-u", str(STAGES / (name + ".py"))],
                cwd=cwd,
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
            )

    for name in (
        "gaia.csv",
        "irsa.csv",
        "nea_ps.csv",
        "exotic_retrieved.json",
        "pypi.json",
        "exotic-4.3.1-py3-none-any.whl",
        "eaConf.json",
    ):
        copy("sources/" + name)
    for name in ("inventory.csv", "inits.json"):
        copy("run_001/" + name)
    stage("verify_release")
    unpack(src, dst)
    for name in ("solve", "stars", "configure"):
        stage(name)
    if mode == "check":
        for name in (
            "accepted.json",
            "apertures.npz",
            "fit_arrays.npz",
            "sampler.json",
            "posterior_summary.json",
            "posterior.npz",
            "exotic.log",
        ):
            copy("run_001/" + name)
        for pattern in (
            "FinalLightCurve*.csv",
            "PlateStatus*.csv",
            "FinalParams*.json",
        ):
            (file,) = (src / "run_001/products/temp").glob(pattern)
            copy(file.relative_to(src))
        copy("qa/sensitivity.csv")
        for file in (src / "qa/tests").glob("*.npz"):
            (dst / "qa/tests").mkdir(exist_ok=True)
            copy(file.relative_to(src))
    else:
        stage("phoenix")

        def models(root):
            return re.findall(
                r"^[0-9a-f]{64} .*$", (root / "logs/phoenix.log").read_text(), re.M
            )

        require(
            len(models(src)) == 35 and sorted(models(src)) == sorted(models(dst)),
            "Model release changed. Review required.",
        )
        stage("guard", run)
        stage("sensitivity")
    for name in ("quality", "check_flux", "intervals"):
        stage(name)
    require(not any(run.rglob("*AAVSO*.txt")), "Unexpected report")
    outcome = dict(
        mode=mode,
        verified_files=count,
        fresh_fit=(mode == "reduce"),
        max_absolute_deltas=compare(src, dst, mode),
    )
    require(verify(src) == count, "Input archive changed")
    (dst / "verification.json").write_text(
        json.dumps(outcome, indent=2, allow_nan=False)
    )
    print("Comparison complete. See verification.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["check", "reduce"])
    parser.add_argument("source")
    parser.add_argument("destination")
    parser.add_argument("--allow-model-downloads", action="store_true")
    args = parser.parse_args()
    if args.mode == "reduce" and not args.allow_model_downloads:
        parser.error("reduce requires --allow-model-downloads")
    replay(args.source, args.destination, args.mode)
