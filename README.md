# RTK Survey Toolkit

A lightweight Python command-line tool for checking planar survey-point CSV data and generating CAD-friendly DXF point drawings. Useful for practice and preliminary data preparation after GNSS/RTK field collection.

## Features

- Checks numeric coordinate fields, missing point IDs, duplicate IDs, and nearby point pairs using a spatial grid.
- Writes a row-by-row QA report; retains valid points with warning flags rather than silently deleting possible repeated observations.
- Draws survey point markers and labels in a DXF file using separate CAD layers, including a flagged-point layer.
- Exports a cleaned numeric CSV and a JSON summary with counts and coordinate bounds.
- Creates a new output subfolder for each run.

The input must already use a consistent planar coordinate system in metres. No CRS is guessed, no vertical datum is transformed, and the tool does not determine survey-grade accuracy or RTK fix quality. Missing elevations are set to zero only for CAD drawing/CSV export. Flagged observations need human review.

## Usage

Python 3.10+:

```sh
python -m pip install -r requirements.txt
mkdir output
python survey_toolkit.py examples/mock_rtk.csv output --tolerance 0.05 --label-height 0.5
```

Input columns: `id,easting,northing,elevation` (elevation optional). Coordinates and units must be pre-established. The included CSV is synthetic and contains deliberate anomalies.

Each run writes:

- `quality_report.csv` — row-level warnings and errors
- `valid_points.csv` — usable numeric point rows
- `survey_points.dxf` — CAD point markers, labels, flagged layer
- `summary.json` — totals, bounds, tolerance

Open the DXF in a CAD application or load it as a vector layer in QGIS. Use the quality report to review flags.

## Tests

```sh
python -m unittest discover -s tests -v
```

Tested with Python 3.12 and ezdxf 1.4.5: input validation, near-duplicate checks across spatial cell boundaries, unique outputs, CSV report, DXF readback and feature counts.

## 中文简介

RTK 测点数据预处理工具：读取平面坐标 CSV，筛查无效坐标、重复编号与相邻疑似重复测点，生成质量检查报告、有效测点 CSV、统计摘要和含标注的 DXF 文件。仅用于内业初步校核与制图，不替代专业测绘质量验收。

GPL-3.0-or-later.
