# Reproducing the pilot

## Environments

The reference reduction ran on macOS arm64 with CPython 3.11.15. Use separate environments for EXOTIC and for plotting and records. The root README describes the Python 3.12 test and plotting environment. Inkpaper comes from its own GitHub release. The EXOTIC environment has a different NumPy version.

~~~sh
python3.11 -m venv .exo
.exo/bin/python -m pip install -r locks/exotic.lock
.exo/bin/python -m pip check
~~~

The lock captures the versions used during the reduction. Package availability and build tools vary across platforms. Run from the repository root with Python assertions enabled.

## Local inputs

Use a trusted, authorized, unpacked copy of the pilot archive. Verify its provenance separately. An adjacent checksum list can detect changes but cannot establish the source of a file. The original checkout is time-limited and an identical allocation may be unavailable.

| Location in the local archive | Required contents |
|---|---|
| Root | `SHA256SUMS` covering all files and `KARAR.json` for the local observation identity |
| `raw/` | The original ZIP identified by the digest in `run_001/summary.json` |
| `run_001/` | Summary, FITS inventory, reviewed local configuration, accepted inputs, native products, logs and captured fit arrays |
| `sources/` | ESA and IRSA snapshots, NASA PS table, retrieved planet parameters, EXOTIC reference data, version metadata and original wheel |
| `qa/` | Reference tables and twelve sets of saved sensitivity samples |
| `logs/phoenix.log` | Model inventory with checksums for a fresh fit |

The archive is a dependency of the pilot replay. The submitted private intake tool and template remain external. The public reader matches the decompressed FITS payloads to the local inventory by SHA-256. It writes to fresh paths and ignores ZIP member paths. See [replay.py](../transit/replay.py) for the exact file contract.

## Check a frozen fit

Set these variables to local paths outside the repository. Each output must be a new directory, separate from the input.

~~~sh
export ARCHIVE="$PWD/../private-archive"
export CHECK_OUT="$PWD/../private-check-01"
export FIG_OUT="$PWD/../private-figures-01"
.exo/bin/python -m transit.replay check "$ARCHIVE" "$CHECK_OUT"
MPLBACKEND=Agg .venv/bin/python -m transit.figures "$ARCHIVE" "$FIG_OUT"
~~~

The check verifies the installed EXOTIC modules against the archived wheel, unpacks 69 FITS payloads, solves local TAN plates and computes mid-exposure BJD_TDB from UTC. The legacy EXOTIC field name contains BJD-UTC. The numeric epoch comes from a BJD-TDB literature row and is used directly. The check also reconstructs the comparison-star selection, normalization and errors. The final column in EXOTIC's light-curve CSV holds the atmospheric correction factor. Use the independently checked airmass field for atmospheric analyses.

The original sampler columns are radius ratio, mid-transit time, inclination and airmass coefficient. The check recomputes eight tables covering plate solutions, times, selection, measurements, intervals, windows, quantiles and the fit grid. It verifies the copied sensitivity summary as a ninth table. `verification.json` records column-wise maximum absolute differences. The table comparison uses absolute tolerance 10⁻⁶ and zero relative tolerance, with additional checks in [quality.py](../transit/stages/quality.py). The frozen fit remains the reference. Optional PyLightcurve catalogue refreshes are blocked during QC.

The figures command verifies the native curve and the 13 sets of intervals against archived samples. It writes colour and monochrome PNG and SVG files to `FIG_OUT`. Preserve those files under the same access controls as the observation.

## Separate reduction

~~~sh
.exo/bin/python -m transit.replay reduce "$ARCHIVE" "$PWD/../private-fit-01" --allow-model-downloads
~~~

The fresh reduction uses the installed EXOTIC command, `curl` and network access for model and catalogue services. Its model list must match the archived 35 URLs and hashes. The wrapper disables external plate solving and AAVSO comparison-star retrieval, blocks report creation and captures arrays for QC. It stops on unexpected interactive choices. The seed was 142011 for the primary run and 20270101 through 20270112 for the checks.

A fresh stochastic fit may vary. Inspect the per-column differences, changes to service responses and sampling diagnostics. Preserve the original archive separately. The release verification used the frozen-fit path. CI exercises synthetic interfaces only.
