# Mini study: Repeatability is not the same as reference agreement

## Practical question

An RTK operator may repeatedly measure the same point and see very similar coordinates. Could those observations still share a systematic offset from independent control coordinates? Repeated point IDs are not automatically mistakes; they may represent legitimate repeat observations.

## Controlled experiment

We create four **fictional** control marks and four measurement replicates per mark. This is a simulated experiment with known reference coordinates, not a real GNSS receiver or field survey.

Both scenarios use identical, symmetric small horizontal noise. The shifted scenario adds a fixed +0.12 m easting and −0.08 m northing offset to every observation. The analysis deliberately does not remove any repeat observations.

- Repeatability: compute each ID's mean coordinate and RMS horizontal distance of the observations from that mean; pool the repeated groups by observation count.
- Reference agreement: compare each point group's mean with its independent reference coordinate; report signed east/north bias, horizontal RMSE across matched point IDs, and maximum horizontal discrepancy.
- A single observation cannot measure repeatability; missing independent references are reported as unavailable, not assumed accurate.

![Residual plot of simulated observations](reference_bias.png)

## Results

Computed using the included script and synthetic CSVs:

| Scenario | Observations | Pooled repeatability RMS | Horizontal RMSE vs reference | Mean east/north bias |
|---|---:|---:|---:|---:|
| No imposed bias | 16 | 7.91 mm | 0.00 mm | 0 / 0 mm |
| Fixed shift | 16 | 7.91 mm | 144.22 mm | +120 / −80 mm |

Both scenarios appear equally stable in repeated measurements. But the fixed-shift scenario has a 144.22 mm horizontal RMSE against the known references. Therefore a small scatter alone cannot show external agreement. A workflow should retain real repeats and explicitly compare against independently established reference marks rather than automatically discarding repeated IDs or declaring good precision from repeatability alone.

The 0 mm RMSE in the first scenario follows from the intentionally symmetric noise; it is not a claim of perfect field accuracy. The reference points are fictional, all coordinates share one hypothetical planar metre system, and no receiver, observation duration, satellite geometry, reference uncertainty, vertical datum or field tolerances are assessed. The configurable review threshold is not a survey standard. Actual accuracy assessment requires suitable independent controls and a documented survey specification.

## Reproduce

```sh
python -m pip install -r requirements.txt
python scripts_experiment.py
mkdir -p output
python survey_toolkit.py examples/control_shifted.csv output --reference examples/control_reference.csv
```

The tool outputs `repeatability.csv`, `reference_residuals.csv`, `summary.json` and the original CAD and QA outputs. The experiment summary is [repeatability_results.csv](repeatability_results.csv).
