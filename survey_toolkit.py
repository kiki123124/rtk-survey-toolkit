"""Validate planar survey point CSVs and export CAD-friendly DXF drawings."""
import argparse
from collections import defaultdict
import csv
from dataclasses import dataclass, field
from datetime import datetime
import json
import math
from pathlib import Path
import tempfile

import ezdxf
from ezdxf.enums import TextEntityAlignment
from repeatability import analyse, read_reference, group_observations


@dataclass
class Point:
    row: int
    point_id: str
    raw_e: str
    raw_n: str
    raw_z: str
    east: float | None = None
    north: float | None = None
    elevation: float | None = None
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)

    @property
    def valid(self):
        return not self.errors


def read_points(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fields = reader.fieldnames or []
        if len(set(fields)) != len(fields) or not {"id", "easting", "northing"} <= set(fields):
            raise ValueError("CSV must contain unique id,easting,northing headers; elevation is optional.")
        points = []
        for row in reader:
            point = Point(reader.line_num, (row.get("id") or "").strip(),
                          (row.get("easting") or "").strip(), (row.get("northing") or "").strip(),
                          (row.get("elevation") or "").strip())
            if not point.point_id:
                point.errors.append("missing_id")
            if None in row:
                point.errors.append("unexpected_extra_column")
            for attr, raw in (("east", point.raw_e), ("north", point.raw_n),
                              ("elevation", point.raw_z)):
                if attr == "elevation" and not raw:
                    point.elevation = 0.0
                    continue
                try:
                    value = float(raw)
                    if not math.isfinite(value) or abs(value) > 1e9:
                        raise ValueError
                    setattr(point, attr, value)
                except ValueError:
                    point.errors.append(f"invalid_{attr}")
            points.append(point)
    return points


def flag_duplicates(points, tolerance):
    """Flag duplicate IDs and near points using neighboring spatial grid cells."""
    if not math.isfinite(tolerance) or not 0.000001 <= tolerance <= 1000000:
        raise ValueError("Tolerance must be between 0.000001 and 1000000 metres.")
    ids = defaultdict(list)
    for p in points:
        if p.point_id:
            ids[p.point_id].append(p)
    for group in ids.values():
        if len(group) > 1:
            for p in group:
                p.warnings.append("duplicate_id")
    cells = defaultdict(list)
    for p in points:
        if not p.valid:
            continue
        cell = (math.floor(p.east / tolerance), math.floor(p.north / tolerance))
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for other in cells[(cell[0] + dx, cell[1] + dy)]:
                    if math.hypot(p.east - other.east, p.north - other.north) <= tolerance:
                        if "near_duplicate_xy" not in other.warnings:
                            other.warnings.append("near_duplicate_xy")
                        if "near_duplicate_xy" not in p.warnings:
                            p.warnings.append("near_duplicate_xy")
        cells[cell].append(p)


def run(input_path, output_dir, tolerance=0.05, label_height=0.5, *,
        scatter_threshold=0.05, reference_path=None):
    if not math.isfinite(label_height) or label_height <= 0:
        raise ValueError("Text height must be positive.")
    points = read_points(input_path)
    flag_duplicates(points, tolerance)
    # Validate options/reference before writing any artifacts.
    group_observations(points, scatter_threshold)
    references = read_reference(reference_path) if reference_path else None
    output_dir = Path(output_dir)
    if not output_dir.is_dir():
        raise ValueError("Output root must be an existing folder.")
    folder = Path(tempfile.mkdtemp(prefix=f"survey_{datetime.now():%Y%m%d_%H%M%S}_",
                                  dir=output_dir))
    valid = [p for p in points if p.valid]
    with (folder / "quality_report.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["row", "id", "easting", "northing", "elevation", "valid", "errors", "warnings"])
        for p in points:
            writer.writerow([p.row, p.point_id, p.raw_e, p.raw_n, p.raw_z,
                             p.valid, ";".join(p.errors), ";".join(p.warnings)])
    with (folder / "valid_points.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["id", "easting", "northing", "elevation", "source_row", "warnings"])
        for p in valid:
            writer.writerow([p.point_id, p.east, p.north, p.elevation, p.row, ";".join(p.warnings)])
    doc = ezdxf.new("R2010")
    doc.units = 6  # metres, never convert or infer a CRS
    doc.header["$PDMODE"] = 35
    doc.header["$PDSIZE"] = label_height * 0.5
    doc.layers.new("SURVEY_POINTS", dxfattribs={"color": 3})
    doc.layers.new("SURVEY_LABELS", dxfattribs={"color": 7})
    doc.layers.new("QA_FLAGGED", dxfattribs={"color": 1})
    model = doc.modelspace()
    for p in valid:
        layer = "QA_FLAGGED" if p.warnings else "SURVEY_POINTS"
        model.add_point((p.east, p.north, p.elevation), dxfattribs={"layer": layer})
        label = "".join(ch if ch.isprintable() else "_" for ch in p.point_id)
        model.add_text(label, dxfattribs={"height": label_height, "layer": "SURVEY_LABELS"}).set_placement(
            (p.east + label_height, p.north + label_height, p.elevation),
            align=TextEntityAlignment.LEFT,
        )
    doc.saveas(folder / "survey_points.dxf")
    extents = None if not valid else {
        "min_easting": min(p.east for p in valid), "max_easting": max(p.east for p in valid),
        "min_northing": min(p.north for p in valid), "max_northing": max(p.north for p in valid),
    }
    report = {
        "total_rows": len(points),
        "valid_coordinate_rows": len(valid),
        "rejected_rows": len(points) - len(valid),
        "duplicate_id_rows": sum("duplicate_id" in p.warnings for p in points),
        "near_duplicate_xy_rows": sum("near_duplicate_xy" in p.warnings for p in points),
        "tolerance_m": tolerance, "bounds": extents,
        "repeatability": analyse(points, folder, scatter_threshold, references),
        "note": "Planar metres; warnings require human review, not automatic deletion. No CRS inferred."
    }
    (folder / "summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return folder, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="CSV with id,easting,northing[,elevation]")
    parser.add_argument("output", help="Existing output folder")
    parser.add_argument("--tolerance", type=float, default=0.05)
    parser.add_argument("--label-height", type=float, default=0.5)
    parser.add_argument("--scatter-threshold", type=float, default=0.05,
                        help="Review threshold for max horizontal displacement from group mean")
    parser.add_argument("--reference", help="Independent reference CSV with matching point IDs")
    args = parser.parse_args()
    try:
        folder, report = run(args.input, args.output, args.tolerance, args.label_height,
                             scatter_threshold=args.scatter_threshold, reference_path=args.reference)
    except (ValueError, OSError, csv.Error) as exc:
        parser.exit(2, f"Error: {exc}\n")
    print(json.dumps(report, indent=2))
    print(f"Outputs: {folder}")


if __name__ == "__main__":
    main()
