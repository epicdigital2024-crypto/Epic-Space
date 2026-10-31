# `test/` - Sample Data & End-to-End Smoke Test

This directory contains **real sample capture data** plus a one-command driver
that reconstructs a full 3D Gaussian Splat scene from it. If it runs to
completion, the repository is proven complete and runnable.

## Contents

```
test/
├── run_reconstruction.py   # One command: stages 1→7 on the sample data
├── scale_refs.yaml         # Measured real-world distance used for scale cross-validation
├── README.md               # This file
└── pano/                   # 7 sample equirectangular panoramas (sample capture)
    ├── back_left.jpg
    ├── back_middle.jpg
    ├── back_right.jpg
    ├── centre.jpg
    ├── front_left.jpg
    ├── front_middle.jpg
    └── front_right.jpg
```

## About the sample data

- **7 equirectangular 360° JPEG panoramas** (`2048x1024`, 2:1 aspect) captured in
  an apartment living room: one at the centre, six around it (front/left/right,
  back/left/middle/right). Captures followed `SOP_DATA_COLLECTION.md`:
  tripod at lens height ~1.50 m, levelled horizon (FlowState/gyro locked),
  ~1.5-2 m spacing, overlapping coverage between neighbours.
- These are downsized copies of the original full-resolution captures
  (originals ~6 MB each) so the repository stays small enough to clone;
  the pipeline is resolution-agnostic.
- `scale_refs.yaml` carries a measured real-world dimension (door height) the
  metric-scale stage (Stage 4) uses as an independent cross-check of the
  camera-height scale prior.

## Run the test reconstruction

Prereqs first (Python deps installed, COLMAP present, NVIDIA GPU for stage 5
onwards) - see the top-level `README.md`, Section "Setup".

From the **repository root**:

```bash
# All stages (1-7): QC -> crops -> SfM -> scale -> 3DGS train -> cleanup -> export
python test/run_reconstruction.py

# Faster: subset of stages (QC + SfM geometry only; no GPU needed)
python test/run_reconstruction.py --stages 1,2,3,4

# Faster: full pipeline but only 2000 training steps
python test/run_reconstruction.py --steps 2000
```

The script:

1. Stages the sample data into the pipeline's expected layout:
   `test/pano/*.jpg` → `data/raw/test/pano/`.
2. Runs every selected stage for `room = "test"` using
   `configs/test_project.yaml` (reduced `train_steps: 6000`).
3. Finishes with a table of every artifact produced.

## What success looks like

Artifacts you should end up with (full run):

| Artifact | Path | Stage |
|---|---|---|
| QC report (7 panoramas, flags) | `reports/test/capture_stats.json` | 1 |
| 126 perspective crops + masks | `data/processed/test/crops/` | 2 |
| SfM model + panorama floorplan | `data/processed/test/sparse/`, `reports/test/sfm_report.json` | 3 |
| Metric sparse model | `data/processed/test/sparse_metric/` | 4 |
| Trained Gaussians | `data/processed/test/splat_trained.ply` | 5 |
| Cleaned Gaussians | `data/processed/test/splat_cleaned.ply` | 6 |
| Deployable scene | `scene/manifest.json`, `scene/visual/test_lod0.splat` (≤20 MB), `test_lod1.splat` (≤10 MB) | 7 |

Reference numbers from a verified run of this exact sample are published in the
top-level `README.md` ("Test reconstruction - verified results").
