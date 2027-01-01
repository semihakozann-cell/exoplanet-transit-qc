# Data provenance and acknowledgements

## Observation and software

The pilot used an allocation of archived MicroObservatory images from [NASA Exoplanet Watch](https://science.nasa.gov/citizen-science/exoplanet-watch/how-to-contribute/data-checkout/). [NASA's Jet Propulsion Laboratory](https://www.jpl.nasa.gov/news/nasa-wants-you-to-help-study-planets-around-other-stars/) manages Exoplanet Watch for NASA's Universe of Learning. The program credits NASA award NNX16AC65A to the Space Telescope Science Institute. The [Center for Astrophysics | Harvard & Smithsonian](https://www.cfa.harvard.edu/facilities-technology/telescopes-instruments/microobservatory-telescope-network) describes the MicroObservatory network. The telescope for this case was Cecilia at Whipple Observatory.

The reduction used [EXOTIC 4.3.1](https://pypi.org/project/exotic/4.3.1/) from the [EXOTIC project](https://github.com/rzellem/EXOTIC). Cite [Zellem et al. (2020)](https://ui.adsabs.harvard.edu/abs/2020PASP..132e4401Z/abstract) and the release used. The [AAVSO Exoplanet Database](https://aavso.org/exoplanet-photometry/) provides a route to contribute light curves. [NASA's submission guide](https://science.nasa.gov/citizen-science/exoplanet-watch/how-to-contribute/how-to-submit-your-data/) details the required observer account and MicroObservatory equipment profile. Submission is outside the scope of this software.

## Reference information

- [NASA Exoplanet Archive](https://exoplanetarchive.ipac.caltech.edu/overview/TrES-3%20b). Inspect all PS rows for TrES-3 b and their timing standards and uncertainties. The pilot uses [Mannaday et al. (2022)](https://ui.adsabs.harvard.edu/abs/2022AJ....164..198M/abstract) for the ephemeris and geometry and [Kokori et al. (2023)](https://ui.adsabs.harvard.edu/abs/2023ApJS..265....4K/abstract) for stellar parameters. Follow the [archive citation guidance](https://exoplanetarchive.ipac.caltech.edu/docs/acknowledge.html).
- [ESA/Gaia/DPAC DR3](https://gea.esac.esa.int/archive/documentation/GDR3/Miscellaneous/sec_credit_and_citation_instructions/). The plate check used proper motions propagated from J2016.0 to the observing epoch. [IRSA](https://irsa.ipac.caltech.edu/data_use_terms.html) provided a second view of the same catalogue. Credit both the mission and the [archive](https://irsa.ipac.caltech.edu/ack.html).
- [Göttingen PHOENIX models](https://phoenix.astro.physik.uni-goettingen.de/) provided specific intensities used by LDTk. The original run used the 35 available models. Model files, directory listings and auxiliary astronomy caches remain external.

The DR3 lookup used the following query at [ESA TAP](https://gea.esac.esa.int/tap-server/tap/sync). For [IRSA TAP](https://irsa.ipac.caltech.edu/TAP/sync), use `gaia_dr3_source` with `SELECT TOP 30000`. Live services and default literature rows can change.

~~~sql
SELECT source_id, ra, dec, pmra, pmdec, phot_g_mean_mag, bp_rp,
       phot_variable_flag, ruwe
FROM gaiadr3.gaia_source
WHERE 1=CONTAINS(POINT('ICRS',ra,dec), CIRCLE('ICRS',268.03,37.55,0.78))
AND phot_g_mean_mag < 18 ORDER BY phot_g_mean_mag ASC
~~~

## Reuse

The repository shares original software and a factual summary of a quality review. Original images, headers, curves, posterior samples, project correspondence, private preparation scripts and catalogue snapshots remain with their respective holders. The observing allocation covered analysis. Public redistribution rights for the image package remain unverified.

For a scientific paper using Exoplanet Watch data, follow the [program's authorship and acknowledgement instructions](https://science.nasa.gov/citizen-science/exoplanet-watch/exoplanet-watch-faqs/), including observer and processor coauthorship and the requested acknowledgement. The CFF entry here credits the software developer. It never substitutes for data attribution.
