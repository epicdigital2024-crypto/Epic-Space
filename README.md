# Epic Space

End-to-end pipeline to reconstruct a room from 360° panoramas into a metric, gravity-aligned 3D Gaussian Splat (3DGS) scene. The workflow goes from panorama QC through Structure-from-Motion (SfM) with COLMAP, metric scaling and alignment, 3DGS training, cleanup, export, and interactive orientation checking.

## Overview

Epic Space takes equirectangular panoramas captured at different positions in a room and produces a navigable, metrically-scaled 3DGS reconstruction. The pipeline is stage-driven, room-scoped (default `living`), and produces structured outputs under `scene/<room>/` plus QC/diagnostic artifacts in `reports/<room>/`.

Key capabilities:
- Panorama ingest + automated QC (resolution/aspect/EXIF/sharpness/exposure/horizon)
- Equirectangular to perspective crop generation for SfM
- COLMAP-based SfM with pose estimation/registration
- Metric scale estimation and gravity/horizon alignment
- 3D Gaussian Splatting training
- Scene cleanup (floater/volume pruning)
- Export packaging for viewer
- Web-based orientation/check viewer

## Directory structure

`
.
+-- colmap/           # COLMAP binaries / third-party assets
+-- configs/          # project.yaml and configs
+-- data/             # Input data
+-- images/           # Input images/crops
+-- reports/          # QC reports, PDFs, diagnostics
¦   +-- stage 1 Qc Report.pdf
¦   +-- Stage 2 Crops Report.pdf
¦   +-- Stage 3 Sfm Report.pdf
¦   +-- Stage 4 Alighnment Report.pdf
¦   +-- living/
+-- scene/            # Per-room outputs
+-- scripts/          # Pipeline stages and utilities
+-- viewer/           # Web viewer
+-- Dockerfile
+-- Makefile
+-- environment.yml
+-- requirements.txt
+-- THIRD_PARTY.md
`

## Setup

### Prerequisites
- Python 3.10+
- COLMAP (bundled under `colmap/` or on PATH)
- CUDA-capable GPU recommended

### Install

Conda:
`ash
conda env create -f environment.yml
conda activate epic-space
`

Pip:
`ash
pip install -r requirements.txt
`

### Environment check
`ash
make env
# or
python scripts/check_env.py
`

## Configuration

Edit `configs/project.yaml`. Stages load it via `config_utils.load_config()`.

## Pipeline stages

| Stage | Make target | Script | Purpose | Key outputs |
|---|---|---|---|---|
| 0 | `make env` | `scripts/check_env.py` | Environment check | Console |
| 1 (Ingest/QC) | `make ingest ROOM=living` | `scripts/stage1_qc.py` | Validate panoramas, generate QC | `reports/living/capture_stats.json`, `reports/living/contact_sheet.jpg`, `reports/living/seam_mask_overlay.jpg`, `reports/living/horizon_check.jpg` |
| 2 (Crops) | `make crops ROOM=living` | `scripts/stage2_crops.py` | Equirectangular to perspective crops | `scene/living/crops/`, `reports/living/sample_crops_grid.jpg` |
| 3 (SfM) | `make sfm ROOM=living` | `scripts/stage3_sfm.py` | COLMAP SfM | `scene/living/sfm/` |
| 4 (Scale/Align) | `make scale ROOM=living` | `scripts/stage4_scale.py` | Metric scale + gravity alignment | `scene/living/scale/` |
| 5 (Train 3DGS) | `make train ROOM=living` | `scripts/stage5_train.py` | 3D Gaussian Splatting training | `scene/living/train/`, `reports/living/val_comparison_*.jpg`, `reports/living/metrics.json` |
| 6 (Cleanup) | `make cleanup ROOM=living` | `scripts/stage6_cleanup.py` | Floater/volume cleanup | `scene/living/cleanup/` |
| 7 (Export) | `make export ROOM=living` | `scripts/stage7_export.py` | Package for viewer | `scene/living/export/` |
| 8 (Check) | `make check ROOM=living` | `scripts/stage8_check.py` | Orientation check web viewer | Served via `viewer/` |

Run directly: `python scripts/pipeline.py <stage> --room living --config configs/project.yaml`

## Stage reports (PDFs)

- [Executive Final Report (PDF)](reports/Namma_Space_Digital_Twin_Final_Report.pdf)
- [Stage 1 QC Report](reports/stage%201%20Qc%20Report.pdf)
- [Stage 2 Crops Report](reports/Stage%202%20Crops%20Report.pdf)
- [Stage 3 SfM Report](reports/Stage%203%20Sfm%20Report.pdf)
- [Stage 4 Alignment Report](reports/Stage%204%20Alighnment%20Report.pdf)
- [Capture Standard Operating Procedure (SOP)](SOP_DATA_COLLECTION.md)

## Code Repository (reconstruction deliverable)

Self-contained repository folder with setup instructions to **reconstruct the
model** end-to-end, plus **sample data inside a test directory**:

- **Folder:** `repository/`
- **Setup instructions:** `repository/README.md` (setup → one-command test reconstruction → full pipeline → troubleshooting)
- **Sample data:** `repository/test/` — 7 equirectangular panoramas (2048x1024, downsized real captures), `scale_refs.yaml`, and `test/run_reconstruction.py` which runs all stages 1→7 in one command
- **Quick start:** `cd repository && python test/run_reconstruction.py`
- **Online link:** https://github.com/epicdigital2024-crypto/namma-space/tree/main/repository
- **Verified results:** `repository/test/verified/` (measured checkpoint JSONs from a stage 1→7 run of the sample)

## Final Deliverables & Packaging

- **Submission Archive:** `dist/epic_space_competition_package.zip`
- **Scene & Multi-Room Venue Validation:** `python scripts/validate_scene.py` (verifies Living Room GLB/splats, `scene/manifest.json`, and 3-room `viewer/data/venue.json` portal/wall integrity & 100% connectivity)
- **A* Pathfinding & Spatial Index Unit Tests:** `node scripts/test_venue_nav.mjs` (verifies all 289 pairwise A* routes across 17 stations, wall clearance, POI lookup, and search ranking)
- **Local Web Viewer Server:** `python scripts/stage8_check.py` (serves `http://localhost:8080/viewer/model.html` and `http://localhost:8080/viewer/pano.html`)

## Multi-Room 360° Spatial Tour, Search, POI Tagging & AR Navigation

The apartment experience spans **3 connected rooms** (`Living Room` + `Kitchen` + `Bedroom Suite`) across **17 calibrated metric 360° stations** on a unified coordinate datum (`+Y` up, floor `Y = 0.00 m`, eye height `1.50 m`):

- **3D Living Digital Twin (`/viewer/model.html` & `/viewer/index.html`):** First-person WASD walkthrough, Orbit Mode, Floorplan view, Cinematic tour, calibrated 360° Pano toggle, projected 3D POI pins, and cross-room portals into `/viewer/pano.html`.
- **Multi-Room 360° Tour (`/viewer/pano.html`):**
  - **Modular Architecture (`viewer/js/`):** Zero-build ES modules (`namma-nav.js` spatial index & A*, `search-ui.js` `Ctrl+K` / `/` fuzzy command palette, `ar-nav.js` 3-tier AR navigator).
  - **Spatial Indexing & POI Editor:** Category-indexed POIs auto-assigned to nearest reachable station, bounds-clamped, with click-to-place (`L`), click-to-inspect/edit/re-aim/delete, `localStorage` persistence, and **Export `venue.json`** / **Import JSON** / **Reset**.
  - **Portal-Constrained A\* Pathfinding:** Any-start to any-destination routing (rooms, stations, or POIs) with turn-by-turn bearings and scaled multi-room polygon minimap with doorways/walls & live camera FOV cone.
  - **Smooth Transitions:** Smooth departure rotation + dolly FOV zoom + GPU frame crossfade dissolve between calibrated panoramas.
  - **3-Tier AR Navigation:** Tier 1 WebXR `immersive-ar` 3D chevron + distance ring; Tier 2 mobile camera pass-through + screen-compensated gyro with compass calibration slider; Tier 3 desktop **AR Waypoint Preview** HUD.

## Visual diagnostics (living)

### Stage 1 QC
![Contact sheet](reports/living/contact_sheet.jpg)
![Seam mask overlay](reports/living/seam_mask_overlay.jpg)
![Horizon check](reports/living/horizon_check.jpg)
![Crop grid sample](reports/living/sample_crops_grid.jpg)
![Thumb centre](reports/living/thumb_fwd_centre.jpg)
![Thumb back middle](reports/living/thumb_fwd_back_middle.jpg)

### Coverage
![Between panoramas path](reports/living/between_panos_path.jpg)

### Stage 5 validation
![val1](reports/living/val_comparison_01.jpg)
![val2](reports/living/val_comparison_02.jpg)
![val3](reports/living/val_comparison_03.jpg)
![val4](reports/living/val_comparison_04.jpg)
![val5](reports/living/val_comparison_05.jpg)
![val6](reports/living/val_comparison_06.jpg)
![val7](reports/living/val_comparison_07.jpg)
![val8](reports/living/val_comparison_08.jpg)

Metrics: [reports/living/metrics.json](reports/living/metrics.json)

## Docker

`ash
docker build -t epic-space .
docker run --gpus all -it -p 8080:8080 -v C:\Namma Space:/workspace epic-space
`

## License

See [THIRD_PARTY.md](THIRD_PARTY.md).

