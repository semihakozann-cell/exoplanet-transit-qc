# Exoplanet Transit QC

Exoplanet Transit QC checks how the choices made during photometry affect the interpretation of a transit. The first case study follows **TrES-3 b** from a local archive of MicroObservatory images through an EXOTIC reduction, an independent timing check and twelve sensitivity runs.

The light curve shows a dip across several comparison-star choices. The evidence for a timing offset is more sensitive to the analysis. Keeping those questions separate is the main reason for this project.

## Pilot at a glance

| Question | Local assessment | Evidence |
|---|---|---|
| Can the light curve inform a diagnostic review? | **Marginal** | All 67 science exposures were retained. The lowest-scatter solution used target flux alone, with substantial drift across the detector. |
| Does this night establish a timing anomaly? | **Inconclusive** | The posterior median of observed minus calculated time was +1.617 min. The central 68% interval spans −0.877 to +3.302 min. |
| How tightly does the observation constrain the radius ratio? | **Inconclusive** | The maximum-likelihood solution lies close to an upper bound. Radius ratio and inclination covary. |

Read the [pilot analysis and QC criteria](docs/pilot.md) for the original estimates, uncertainty summaries and sensitivity checks. These are project assessments. AAVSO submission and review are separate processes.

## Run the public tests

Use Python 3.12 and Git. The public tests generate synthetic inputs locally. They check archive handling, the light-curve interface, uncertainty summaries, research records and the source export.

~~~sh
git clone --branch v0.1.0 https://github.com/semihakozann-cell/exoplanet-transit-qc.git
cd exoplanet-transit-qc
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r locks/figures.lock -r locks/records.lock -r requirements.txt
python -m pip check
MPLBACKEND=Agg python -m unittest discover -v
python -m phenoblast.validate phenoblast/example.json --root .
~~~

[Inkpaper](https://github.com/semihakozann-cell/inkpaper) is an independent dependency installed from its GitHub release. The [test workflow](.github/workflows/tests.yml) uses public software and synthetic fixtures. It has read-only repository permissions.

## Reproduce the observation

The real-data workflow requires an authorized copy of the pilot archive. The repository contains the analysis code and a written account of the pilot. The observer's FITS files, identifiers, private links, original EXOTIC products and derived measurements stay in the local archive.

1. Follow the [reproduction protocol](docs/reproduction.md) to verify the archive and the installed EXOTIC 4.3.1 release.
2. Use `transit.replay check` to recompute the astrometric and photometric checks against the archived fit. Use `reduce` for a separate fit in a fresh directory.
3. Use `transit.figures` to render separate figures. The original products remain intact.
4. Record the hypothesis, decisions, inputs and software versions using the [PhenoBlast record profile](docs/records.md).

The pilot contains observation-specific checks. Review the target, instrument, ephemeris, frame counts and selection criteria before adapting it to another observation.

## Attribution

**Project owner and developer** · Semiha Kozan

This independent software project uses [EXOTIC](https://github.com/rzellem/EXOTIC) and discusses a pilot based on [NASA Exoplanet Watch](https://science.nasa.gov/citizen-science/exoplanet-watch/) and [MicroObservatory](https://www.cfa.harvard.edu/facilities-technology/telescopes-instruments/microobservatory-telescope-network) observations. NASA, JPL, the observing facilities and AAVSO are credited for their respective roles. Institutional affiliation or endorsement is neither claimed nor implied.

[Data provenance and acknowledgements](docs/sources.md) · [Software licenses](docs/licenses.md) · [MIT license](LICENSE) · [Cite the software](CITATION.cff)
