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
