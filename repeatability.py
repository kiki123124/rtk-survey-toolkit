"""Separate measurement repeatability from independent reference agreement."""
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
import csv
import math
from statistics import fmean


@dataclass(frozen=True)
class Repeatability:
    point_id: str
    observations: int
    mean_easting: float
    mean_northing: float
    # RMS distance to group mean: descriptive measure, not external accuracy.
    rms_scatter_m: float | None
    max_scatter_m: float | None
    exceeds_scatter_threshold: bool


@dataclass(frozen=True)
class CheckpointResidual:
    point_id: str
    observations: int
    delta_easting_m: float
    delta_northing_m: float
    horizontal_error_m: float


def group_observations(points, scatter_threshold):
    if not math.isfinite(scatter_threshold) or scatter_threshold <= 0:
        raise ValueError("Scatter threshold must be positive and finite.")
    groups = defaultdict(list)
    for p in points:
        if p.valid:
            groups[p.point_id].append(p)
    summaries = []
    for point_id, group in sorted(groups.items()):
        mean_e = fmean(p.east for p in group)
        mean_n = fmean(p.north for p in group)
        residuals = [math.hypot(p.east - mean_e, p.north - mean_n) for p in group]
        enough = len(group) >= 2
        rms = math.sqrt(fmean(r**2 for r in residuals)) if enough else None
        max_disp = max(residuals) if enough else None
        summaries.append(Repeatability(point_id, len(group), mean_e, mean_n, rms,
                                       max_disp, enough and max_disp > scatter_threshold))
    return summaries


def read_reference(path):
    """Strict independent planar reference points; ambiguous IDs are rejected."""
    references = {}
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fields = reader.fieldnames or []
        if len(fields) != len(set(fields)) or not {"id", "easting", "northing"} <= set(fields):
            raise ValueError("Reference CSV requires unique id,easting,northing headers.")
        for row in reader:
            point_id = (row.get("id") or "").strip()
            if not point_id or point_id in references:
                raise ValueError(f"Reference row {reader.line_num} has missing or duplicate ID.")
            try:
                east, north = float(row["easting"]), float(row["northing"])
            except (TypeError, ValueError):
                raise ValueError(f"Invalid coordinates in reference row {reader.line_num}.") from None
            if not all(math.isfinite(x) and abs(x) <= 1e9 for x in (east, north)):
                raise ValueError(f"Invalid coordinates in reference row {reader.line_num}.")
            references[point_id] = (east, north)
    if not references:
        raise ValueError("Reference CSV contains no points.")
    return references


def compare_reference(groups, references):
    residuals = []
    for group in groups:
        if group.point_id in references:
            east, north = references[group.point_id]
            de, dn = group.mean_easting - east, group.mean_northing - north
            residuals.append(CheckpointResidual(group.point_id, group.observations, de, dn,
                                                math.hypot(de, dn)))
    n = len(residuals)
    summary = {"matched_reference_points": n,
               "unmatched_reference_ids": sorted(set(references) - {r.point_id for r in residuals}),
               "mean_easting_bias_m": None, "mean_northing_bias_m": None,
               "horizontal_rmse_m": None, "max_horizontal_error_m": None}
    if n:
        summary.update(mean_easting_bias_m=fmean(r.delta_easting_m for r in residuals),
                       mean_northing_bias_m=fmean(r.delta_northing_m for r in residuals),
                       horizontal_rmse_m=math.sqrt(fmean(r.horizontal_error_m**2 for r in residuals)),
                       max_horizontal_error_m=max(r.horizontal_error_m for r in residuals))
    return residuals, summary


def _write_rows(path, rows, model):
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=tuple(model.__dataclass_fields__))
        writer.writeheader()
        writer.writerows(asdict(row) for row in rows)


def analyse(points, folder, scatter_threshold, references=None):
    groups = group_observations(points, scatter_threshold)
    _write_rows(folder / "repeatability.csv", groups, Repeatability)
    repeated = [row for row in groups if row.observations >= 2]
    count = sum(row.observations for row in repeated)
    pooled = (math.sqrt(sum(row.observations * row.rms_scatter_m**2 for row in repeated) / count)
              if count else None)
    summary = {
        "unique_valid_point_ids": len(groups),
        "repeated_point_ids": len(repeated),
        "scatter_threshold_m": scatter_threshold,
        "pooled_rms_scatter_m": pooled,
        "groups_over_scatter_threshold": sum(row.exceeds_scatter_threshold for row in repeated),
        "reference_agreement": None,
        "note": "Scatter about each group mean describes repeatability, not independent accuracy. "
                "No automatic deletion, CRS or survey acceptance threshold is inferred.",
    }
    if references is not None:
        residuals, check_summary = compare_reference(groups, references)
        _write_rows(folder / "reference_residuals.csv", residuals, CheckpointResidual)
        summary["reference_agreement"] = check_summary
    return summary
