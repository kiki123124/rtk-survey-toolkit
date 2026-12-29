import csv
import json
from pathlib import Path
import sys
import tempfile
import unittest

import ezdxf
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from survey_toolkit import read_points, flag_duplicates, run


class ToolkitTest(unittest.TestCase):
    def test_workflow_and_dxf_readback(self):
        with tempfile.TemporaryDirectory() as folder:
            result, summary = run(ROOT / "examples/mock_rtk.csv", folder)
            self.assertEqual(summary["total_rows"], 6)
            self.assertEqual(summary["valid_coordinate_rows"], 5)
            self.assertEqual(summary["rejected_rows"], 1)
            self.assertEqual(summary["duplicate_id_rows"], 2)
            self.assertEqual(summary["near_duplicate_xy_rows"], 2)
            doc = ezdxf.readfile(result / "survey_points.dxf")
            self.assertEqual(doc.units, 6)
            self.assertEqual(len(doc.modelspace().query("POINT")), 5)
            self.assertEqual(len(doc.modelspace().query("TEXT")), 5)
            with (result / "quality_report.csv").open(encoding="utf-8-sig") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(rows[4]["valid"], "False")
            self.assertIn("invalid_east", rows[4]["errors"])
            self.assertEqual(json.loads((result/"summary.json").read_text()), summary)
            second, _ = run(ROOT / "examples/mock_rtk.csv", folder)
            self.assertNotEqual(result, second)

    def test_repeatability_cannot_detect_constant_bias(self):
        with tempfile.TemporaryDirectory() as root:
            ref = ROOT / "examples/control_reference.csv"
            _, result_a = run(ROOT / "examples/control_unbiased.csv", root, reference_path=ref)
            output, result_b = run(ROOT / "examples/control_shifted.csv", root, reference_path=ref)
            a, b = result_a["repeatability"], result_b["repeatability"]
            self.assertEqual(b["repeated_point_ids"], 4)
            self.assertAlmostEqual(a["pooled_rms_scatter_m"], b["pooled_rms_scatter_m"], places=7)
            self.assertAlmostEqual(b["pooled_rms_scatter_m"], 0.007905694, places=6)
            self.assertAlmostEqual(a["reference_agreement"]["horizontal_rmse_m"], 0.0, places=7)
            self.assertAlmostEqual(b["reference_agreement"]["horizontal_rmse_m"], 0.14422205, places=6)
            self.assertAlmostEqual(b["reference_agreement"]["mean_easting_bias_m"], .12, places=6)
            self.assertEqual(b["groups_over_scatter_threshold"], 0)
            with (output / "reference_residuals.csv").open(encoding="utf-8-sig") as handle:
                self.assertEqual(len(list(csv.DictReader(handle))), 4)

    def test_repeatability_no_reference_and_single_observation(self):
        with tempfile.TemporaryDirectory() as root:
            points = Path(root) / "one.csv"
            points.write_text("id,easting,northing\nP01,1,2\n")
            result, summary = run(points, root)
            self.assertIsNone(summary["repeatability"]["pooled_rms_scatter_m"])
            self.assertIsNone(summary["repeatability"]["reference_agreement"])
            with (result / "repeatability.csv").open(encoding="utf-8-sig") as handle:
                self.assertEqual(list(csv.DictReader(handle))[0]["rms_scatter_m"], "")
            ambiguous = Path(root) / "refs.csv"
            ambiguous.write_text("id,easting,northing\nP01,1,2\nP01,2,3\n")
            with self.assertRaisesRegex(ValueError, "duplicate ID"):
                run(points, root, reference_path=ambiguous)

    def test_bad_header_and_tolerance(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "bad.csv"
            path.write_text("name,x,y\nA,1,2\n")
            with self.assertRaises(ValueError):
                read_points(path)
            for val in [0, -1, float("inf")]:
                with self.assertRaises(ValueError):
                    flag_duplicates([], val)

    def test_near_points_across_cell_boundary(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "test.csv"
            path.write_text("id,easting,northing\nA,0.049,0\nB,0.051,0\nC,1,1\n")
            points = read_points(path)
            flag_duplicates(points, 0.05)
            self.assertIn("near_duplicate_xy", points[0].warnings)
            self.assertIn("near_duplicate_xy", points[1].warnings)
            self.assertNotIn("near_duplicate_xy", points[2].warnings)


if __name__ == "__main__":
    unittest.main(verbosity=2)
