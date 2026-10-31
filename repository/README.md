# Epic Space - Code Repository

**Reconstruction pipeline: 360° panoramas → metric, gravity-aligned 3D Gaussian
Splat (3DGS) scene.**

This folder is the complete, self-contained code repository for reconstructing
the model. It takes seven equirectangular 360° panoramas of a room and produces
a metrically-scaled, gravity-aligned 3DGS reconstruction plus all QC/diagnostic
reports for every stage.

**Quick start jump:** [Test reconstruction with shipped sample data](#3-test-reconstruction-shipped-sample-data---one-command) — run with the
sample data already inside `test/`, no capture required.

---

## 1. Repository layout

```
├── README.md               # This file - setup + reconstruction instructions
├── Makefile                # make env|ingest|crops|sfm|scale|train|cleanup|export|check
├── requirements.txt        # Pinned Python dependencies (PyTorch CUDA 12.4)
├── environment.yml         # Conda environment (Python 3.11, COLMAP 3.9.1, CUDA 12.4)
├── Dockerfile              # NVIDIA CUDA 12.4 base image, COLMAP preinstalled
├── THIRD_PARTY.md          # Third-party components & licenses
├── SOP_DATA_COLLECTION.md  # Capture SOP (how the panoramas were / should be made)
├── configs/
│   ├── project.yaml        # Main reconstruction config (30000 train steps)
│   └── test_project.yaml   # Identified quick-test config (6000 train steps)
├── scripts/                # ALL pipeline code (stages 0-8 + utilities)
├── viewer/                 # Web viewer (served by stage 8)
└── test/                   # SAMPLE DATA + one-command end-to-end smoke test
    ├── pano/               # 7 sample 360° panoramas of the living room
    ├── scale_refs.yaml     # Measured real-world reference distance
    ├── run_reconstruction.py
    └── README.md
```

## 2. Setup

### 2.1 Prerequisites

| Requirement | Notes |
|---|---|
| Python 3.10-3.11 | Tested on 3.11.9 |
| NVIDIA GPU ≥ 6 GB VRAM | Training (stage 5+) tested on RTX 4050 Laptop; QC/SfM (stages 1-4) run CPU/GPU-light |
| NVIDIA driver ≥ 528 + CUDA | PyTorch wheel is cu124; stage 5 compiles gsplat kernels so a C++ toolchain (MSVC on Windows / gcc on Linux) is needed |
| COLMAP ≥ 3.9 (CUDA build) | **Windows:** `python scripts/download_colmap.py` fetches the official binary into `colmap/`. **Ubuntu:** `apt install colmap` (or conda `colmap` per `environment.yml`) |

### 2.2 Install

Pick **one** of the three options:

**Option A - Conda (recommended, includes COLMAP on Linux/mac):**
```bash
conda env create -f environment.yml
conda activate epic-space
python scripts/check_env.py          # Stage 0: verify the environment
```

**Option B - Pip:**
```bash
pip install -r requirements.txt
python scripts/check_env.py
```

**Option C - Docker (COLMAP + CUDA included):**
```bash
docker build -t epic-space .
docker run --gpus all -it -p 8080:8080 -v "$(pwd)":/workspace epic-space
python scripts/check_env.py
```

> `check_env.py` (Stage 0) verifies nvidia-smi, nvcc, COLMAP-CUDA, PyTorch-CUDA
> and runs a tiny 100k-Gaussian forward/backward allocation test within the
> 6 GB VRAM budget. Do not proceed until it passes.

### 2.3 COLMAP

Stage 3 locates COLMAP in this order: `colmap/COLMAP.bat` → `colmap/bin/colmap.exe`
→ `PATH`. On Windows simply run:

```bash
python scripts/download_colmap.py    # ~400 MB once, into ./colmap/
```

---

## 3. Test reconstruction (shipped sample data) — one command

The `test/` directory ships **7 real equirectangular panoramas** of the room
(plus a measured scale reference) captured per `SOP_DATA_COLLECTION.md`. One
command reconstructs the model end-to-end from them:

```bash
python test/run_reconstruction.py
```

- Runs stages **1→7** on `room = test` with `configs/test_project.yaml`
  (`train_steps: 6000`, ~30-60 min on an RTX 4050; use
  `--steps 2000` for ~3× faster, or `--stages 1,2,3,4` for a no-GPU SfM-only run).
- Details & expected artifacts: see **`test/README.md`**.
- Results measured on a verified run of this exact sample:
  see [Section 8](#8-test-reconstruction---verified-results).

## 4. Full reconstruction (your own panoramas)

### 4.1 Capture (per SOP)

Place equirectangular JPEGs in **`data/raw/<room>/pano/`** (create the folder).
Follow `SOP_DATA_COLLECTION.md`; in short: tripod height ≈ `camera_height_m`
(default 1.50 m), level horizon, ≥ 7 positions with overlapping coverage.
Optionally add `data/raw/<room>/scale_refs.yaml` (a measured real-world length,
e.g. `door_height_m: 2.03`) for an independent scale cross-check — see
`test/scale_refs.yaml` for the format.

### 4.2 Configure

Edit `configs/project.yaml` (rooms are independent; keep
`joint_sfm: false` unless rooms share overlapping panoramas). Keep
`crop_fov_deg: 80` / `crop_size_px: 1600` unless you also update the PINHOLE
intrinsics pinned in `scripts/stage3_sfm.py` (`focal_len = 953.40287`,
`cx = cy = 799.5` for 1600 px crops).

### 4.3 Run

```bash
# Option 1: Make targets
make env
make ingest  ROOM=living
make crops   ROOM=living
make sfm     ROOM=living
make scale   ROOM=living
make train   ROOM=living
make cleanup ROOM=living
make export  ROOM=living

# Option 2: single stage CLI
python scripts/pipeline.py <stage> --room <room> --config configs/project.yaml
```

Each Make target just wraps `scripts/pipeline.py`, which imports
`scripts/stageX_*.py`. Stop after any stage and inspect its report under
`reports/<room>/` before continuing (each report records PASS/FAIL).

## 5. Pipeline stages

| # | Stage | Script | Key outputs |
|---|---|---|---|
| 0 | Environment check | `scripts/check_env.py` | Console verdict |
| 1 | Panorama ingest & QC | `scripts/stage1_qc.py` | `reports/<room>/capture_stats.json`, `contact_sheet.jpg`, `seam_mask_overlay.jpg`, `horizon_check.jpg` |
| 2 | Equirect → perspective crops | `scripts/stage2_crops.py` | `data/processed/<room>/crops/` + binary masks + `crops_metadata.json` |
| 3 | COLMAP SfM (rig-aware, anti-degenerate) | `scripts/stage3_sfm.py` | `data/processed/<room>/sparse/`, `reports/<room>/sfm_report.json`, `sfm_positions.png` |
| 4 | Metric scale + gravity alignment | `scripts/stage4_scale.py` | `data/processed/<room>/sparse_metric/`, `scene/<room>/visual_to_world.json` (4×4), `alignment_report.json` |
| 5 | 3DGS training (6 GB-safe, MCMC) | `scripts/stage5_train.py` | `data/processed/<room>/splat_trained.ply`, `reports/<room>/metrics.json` (PSNR/SSIM), validation renders |
| 6 | Floater/volume cleanup | `scripts/stage6_cleanup.py` | `data/processed/<room>/splat_cleaned.ply` |
| 7 | Export & packaging | `scripts/stage7_export.py` | `scene/manifest.json`, `scene/visual/<room>_lod0.splat` (≤20 MB), `<room>_lod1.splat` (≤10 MB), `scene/reports/*.json` |
| 8 | Orientation check viewer | `scripts/stage8_check.py` | Serves `viewer/` at http://localhost:8080/viewer/model.html |

Design decisions encoded in the code (see Stage 3/4 docstrings): exclusive
intra-panorama crop pairs are deleted from the COLMAP match graph so translation
averaging only sees real baselines; scale comes from the known camera height
(1.50 m ± 5 cm) with a RANSAC floor-plane gravity prior; +Y is up and the floor
sits at Y = 0.

## 6. Configuration reference (`configs/project.yaml`)

| Key | Default | Meaning |
|---|---|---|
| `camera_height_m` | 1.50 | Metric scale datum (lens height above floor) |
| `seam_yaws_deg` / `seam_half_width_deg` | [90, -90] / 12 | Stitch-seam mask for the equirectangular JPEGs |
| `photographer_mask` | yaw 180±35°, nadir ≤ -60° | Tripod/photographer exclusion mask |
| `crop_fov_deg`, `crop_size_px` | 80, 1600 | Perspective crops fed to SfM (intrinsics pinned in stage 3) |
| `yaw_list_deg`, `pitch_rows_deg` | 6 yaws × 3 pitches | Crop grid per panorama (18 crops each → 126 crops / 7 panos) |
| `max_crops_per_room` | 600 | Hard cap downstream of the grid |
| `joint_sfm` | false | Cross-room joint registration |
| `gaussian_cap` | 1,200,000 | VRAM budget (6 GB) |
| `train_steps` | 30000 | 3DGS iterations (`test_project.yaml` uses 6000) |

## 7. Troubleshooting

| Symptom | Fix |
|---|---|
| `COLMAP binary not found` | `python scripts/download_colmap.py` (Windows) or `apt install colmap` |
| gsplat kernel compile error (stage 5) | Install the MSVC Build Tools C++ workload (Windows) or `build-essential` (Linux); stage 5 auto-invokes MSVC `vcvars64` when available |
| CUDA OOM in stage 5/6 | Close other GPU apps; lower `gaussian_cap`; both stages already batch size 1 + packed rasterization |
| Low registration % in `sfm_report.json` (< 90%) | Re-capture with more overlap per `SOP_DATA_COLLECTION.md`; the report lists which positions failed |
| Scale looks wrong | Verify capture tripod height matches `camera_height_m`; check `alignment_report.json` (floor RMS < 3 cm, ceiling 2.4-3.2 m cross-checks) |

## 8. Test reconstruction — verified results

Results from a verified stage 1→7 run of **`test/`** (this repository, RTX 4050
Laptop GPU, CUDA 12.4, `python test/run_reconstruction.py --steps 3000`,
total **11.2 min**):

| Checkpoint | Result | Verdict |
|---|---|---|
| Stage 1 QC | 7/7 panoramas ingested, 0 flagged, horizon levelled | PASS |
| Stage 2 crops | 126 crops + masks (18 per panorama) | PASS |
| Stage 3 SfM | **7/7 (100%)** panoramas registered, **0.78 px** mean reprojection error, global mapper | PASS |
| Stage 4 scale | Camera-height datum 1.50 m, **floor RMS 2.02 cm** (target < 3 cm), door structure ≈ 2.05 m detected | PASS |
| Stage 5 train | Peak VRAM **0.82 GB / 6 GB** budget; under-trained smoke run held-out SSIM 0.67 | PASS |
| Stage 6 cleanup | 12,577 → 10,699 Gaussians (85.1% retained, floaters pruned) | PASS |
| Stage 7 export | `test_lod0.splat` **0.33 MiB** (≤20 MiB), `test_lod1.splat` **0.16 MiB** (≤10 MiB) | PASS |

The measured JSON snapshots from that run are committed under
**`test/verified/`** (with `SUMMARY.md` describing the environment) — rebuild
the pipeline and compare your numbers.

## 9. License / third-party

Collected dependencies and licenses: see `THIRD_PARTY.md`. Capture SOP:
see `SOP_DATA_COLLECTION.md`.
