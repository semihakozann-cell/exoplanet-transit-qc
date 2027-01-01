"""Run the installed EXOTIC console script unmodified. Enforce local-only output and log QC arrays."""

import builtins
import json
import os
import runpy
import sys
from pathlib import Path

import numpy as np

root = Path.cwd()
cfg = json.loads(Path("inits.json").read_text())
u = cfg["user_info"]
assert u["Plate Solution? (y/n)"] == u["Add Comparison Stars from AAVSO? (y/n)"] == "n"
assert u["AAVSO Observer Code (blank if none)"] == os.environ["OBSERVER"]
assert (
    u["Directory of Darks"]
    == u["Directory of Flats"]
    == u["Directory of Biases"]
    == None
)
assert Path(u["Directory to Save Plots"]).resolve() == root / "products"
assert not list(Path("products").glob("*Final*")) and not list(
    Path("products/temp").glob("Final*")
)


def at_main():
    f = sys._getframe(1)
    while f and not (
        f.f_code.co_name == "main" and f.f_code.co_filename.endswith("/exotic.py")
    ):
        f = f.f_back
    return f.f_locals if f else {}


def audit(event, args):
    if event == "socket.getaddrinfo" and any(
        s in str(args[0]).lower() for s in ("aavso.org", "astrometry.net")
    ):
        raise PermissionError("Local: external service disabled")
    if event != "open" or not isinstance(args[0], (str, bytes)):
        return
    name = os.path.basename(os.fsdecode(args[0]))
    if (
        "AAVSO" in name.upper()
        and name.lower().endswith(".txt")
        and args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT)
    ):
        raise PermissionError(
            "Local QC gate: local AAVSO file creation intentionally blocked"
        )
    if name == "psf_data_target.txt" and args[2] & os.O_CREAT:
        v = at_main()
        if v:
            np.savez_compressed(
                "apertures.npz",
                **v["aper_data"],
                **{"psf_" + k: a for k, a in v["psf_data"].items()},
                **{
                    k: v[k]
                    for k in (
                        "times",
                        "jd_times",
                        "airmass",
                        "apers",
                        "annuli",
                        "ld",
                        "goodmask",
                    )
                },
            )
            Path("accepted.json").write_text(
                json.dumps(
                    dict(
                        planet=v["pDict"],
                        ld=[v["ld" + str(i)] for i in range(4)],
                        obs=v["exotic_infoDict"],
                    ),
                    indent=2,
                    default=str,
                )
            )
    if name.startswith("FinalLightCurve_") and args[2] & os.O_CREAT:
        v = at_main()
        if v:
            m = v["myfit"]
            Path("posterior_summary.json").write_text(
                json.dumps(
                    dict(
                        params=m.parameters,
                        errors=m.errors,
                        bounds=m.bounds,
                        keys=list(m.__dict__),
                    ),
                    default=lambda a: np.asarray(a).tolist(),
                    indent=2,
                )
            )
            arr = {
                k: getattr(m, k)
                for k in (
                    "time",
                    "data",
                    "dataerr",
                    "airmass",
                    "airmass_model",
                    "transit",
                    "residuals",
                    "detrended",
                )
            }
            np.savez_compressed(
                "fit_arrays.npz",
                **arr,
                **{k: v[k] for k in ("gi", "si", "goodmask", "durs")},
            )
            if hasattr(m, "results") and "samples" in m.results:
                r = m.results
                np.savez_compressed("posterior.npz", samples=r["samples"])
                Path("sampler.json").write_text(
                    json.dumps(
                        {
                            k: r[k]
                            for k in (
                                "niter",
                                "ncall",
                                "ess",
                                "logz",
                                "logzerr",
                                "paramnames",
                                "posterior",
                                "insertion_order_MWW_test",
                            )
                            if k in r
                        },
                        default=lambda a: np.asarray(a).tolist(),
                        indent=2,
                    )
                )


sys.addaudithook(audit)


# Per-field choices only on the exact retrieved record already reviewed.
def reviewed(prompt=""):
    print(prompt, end="", flush=True)
    if prompt.strip() in ("Enter 1 or 2:", "Which option do you choose? (1/2/3):"):
        assert json.loads(Path("eaConf.json").read_text()) == json.loads(
            (root.parent / "sources/eaConf.json").read_text()
        ), "NEA changed. Re-review required"
        print("2")
        return "2"
    raise RuntimeError("Unreviewed question. Stop.")


builtins.input = reviewed
ex = str(Path(sys.executable).parent / "exotic")
assert Path(ex).is_file()
sys.argv = [ex, "--reduce", str(root / "inits.json")]
print("CLI", sys.argv, flush=True)
runpy.run_path(ex, run_name="__main__")
