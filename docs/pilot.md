# TrES-3 b on 14 October 2011 UTC

This retrospective review preserves the original EXOTIC 4.3.1 fit. It asks how well a single ground-based transit can support two different uses, inspecting a transit-shaped dip and estimating its timing and geometry.

## What the images support

MicroObservatory's Cecilia telescope recorded 67 science exposures of 60 seconds each. The predicted contacts place 20 measurements before transit, 27 inside and 20 after. All 67 were retained. Independent local plate solutions recovered the target in every image. The largest difference between the EXOTIC and Astropy barycentric time calculations was about 0.041 ms. This comparison checks numerical agreement. The absolute camera clock remains a separate source of uncertainty.

The target moved across a range of 43.61 pixels in one detector axis and 116.48 in the other. The archive supplied two dark frames from different instruments. The reduction used neither of them. Matching dark, flat and bias corrections were unavailable. The airmass ranged from 1.265 to 3.825. Residual scatter rose from 1.25% at or above 20° altitude to 1.82% in the last ten exposures below 20°.

Among 1,904 candidate configurations, the lowest-scatter solution used the target alone. Four comparison stars were tested. In a separate window check, the mean central depression was 2.11% for the target alone and 1.62% relative to the geometric mean of the four references. Individual reference choices gave 1.35% to 2.01%. The central window contained 12 measurements within 18 minutes of the predicted centre. The baseline contained 37 measurements at least 45 minutes away. These descriptive comparisons share the same exposures.

## Timing and geometry

The calculation uses the [Mannaday et al. (2022)](https://ui.adsabs.harvard.edu/abs/2022AJ....164..198M/abstract) ephemeris with T₀ = 2454185.911149 BJD_TDB, P = 1.30618628 days and epoch 1273. This gives a predicted centre of 2455848.68628344 BJD_TDB.

| Quantity | Archived result | Interpretation |
|---|---|---|
| Mid-transit time | 2455848.688331065 ± 0.001354836 BJD_TDB | Maximum-likelihood point with formal posterior standard deviation |
| Observed minus calculated time (O−C) | +2.949 ± 1.951 min | Same point relative to the fixed ephemeris |
| Posterior O−C | +1.617 min, central 68% interval [−0.877, +3.302] min | The central 95% interval [−3.062, +3.786] min also contains zero |
| Planet-to-star radius ratio | 0.20435 ± 0.02323 | Maximum-likelihood point near the 0.205625 upper limit |
| Posterior radius ratio | 0.16908, central 68% interval [0.14314, 0.19368] | Correlation with inclination was −0.717 |
| Area ratio and peak flux loss | 4.18% and about 2.70% | The squared radius ratio and the limb-darkened model depth differ in this grazing geometry |

The formal uncertainty on the predicted centre is about 5.08 seconds under independent propagation. The ephemeris covariance is unknown. The posterior intervals condition on the chosen photometry, model and fixed ephemeris. They leave additional uncertainty from calibration and model selection.

The original scatter was 1.3233%. The standard deviation of detrended residuals was 1.3497%. Reduced χ² was about 1.08. With few long-duration bins, correlated noise remains possible.

## Twelve sensitivity checks

The checks comprised one repeat, two altitude cuts, one joint change to the timing and radius bounds, four individual comparison stars, two apertures and two sky annuli. With wider bounds the timing standard deviation reached 3.77 minutes. Changing the sky annulus moved the maximum-likelihood O−C from −3.06 to +3.74 minutes. The corresponding posterior medians were +0.10 and +1.10 minutes. These estimates describe different features of an asymmetric distribution.

## Local QC decisions

- **Marginal** applies to the light curve. The signal can be inspected with explicit calibration, drift and comparison-star caveats.
- **Inconclusive** applies to a timing anomaly and to a precise radius estimate. The timing interval includes zero and the geometry depends on the allowed parameter range. A single event cannot establish a sequence of transit timing variations.
- **Invalid** is reserved for demonstrated critical faults such as a wrong target, unrecoverable time scale or corrupt science pixels. The checks found no such fault here. Missing verification calls for further review.

The original local disposition remains `NOT_SUBMISSION_READY`. The software produces no AAVSO submission. The [archived AAVSO format](https://archive.aavso.org/aavso-exoplanet-report-file-format/) describes photometry relative to one or more comparison stars. The target-only optimum merits a separate format review. The [AAVSO observing guidance](https://aavso.org/exoplanet-photometry/) describes calibration and tracking practices. The [Exoplanet Watch FAQ](https://science.nasa.gov/citizen-science/exoplanet-watch/exoplanet-watch-faqs/) also invites participants to seek advice or submit an uncertain curve for team review. The local labels and altitude checks express this project's judgment. They carry no institutional acceptance or rejection decision.
