"""Generate controlled repeatable measurements with and without horizontal bias."""
from pathlib import Path
import csv
import json
import tempfile
from survey_toolkit import run

root = Path(__file__).resolve().parent
reference = root / "examples/control_reference.csv"
with reference.open() as handle:
    marks = list(csv.DictReader(handle))
# Four repeat observations share the same small symmetric simulated errors.
noise = [(0.008, -0.006), (-0.008, 0.006), (0.004, 0.003), (-0.004, -0.003)]
results = []
with tempfile.TemporaryDirectory() as temp:
    for scenario, bias_e, bias_n in [("unbiased", 0, 0), ("shifted", 0.12, -0.08)]:
        observations = root / "examples" / f"control_{scenario}.csv"
        with observations.open("w", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(("id", "easting", "northing"))
            for mark in marks:
                for de, dn in noise:
                    writer.writerow((mark["id"], f"{float(mark['easting'])+bias_e+de:.3f}",
                                     f"{float(mark['northing'])+bias_n+dn:.3f}"))
        _, result = run(observations, temp, reference_path=reference)
        qa = result["repeatability"]
        ref = qa["reference_agreement"]
        results.append({"scenario": scenario, "observations": result["valid_coordinate_rows"],
                        "repeated_ids": qa["repeated_point_ids"],
                        "pooled_rms_scatter_m": qa["pooled_rms_scatter_m"],
                        "reference_horizontal_rmse_m": ref["horizontal_rmse_m"],
                        "mean_easting_bias_m": ref["mean_easting_bias_m"],
                        "mean_northing_bias_m": ref["mean_northing_bias_m"]})
path = root / "studies" / "repeatability_results.csv"
with path.open("w", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=tuple(results[0]))
    writer.writeheader()
    writer.writerows(results)
print(json.dumps(results, indent=2))
