# Verified Run — Sample-Data Test Reconstruction

This directory holds the **measured outputs of a verified stage 1→7 run** of
`test/run_reconstruction.py` against the exact sample data in `test/pano/`.
Rebuild the pipeline yourself and compare your JSONs against these.

## Environment of the verified run

| Item | Value |
|---|---|
| Date | 2026-10-31 |
| OS | Windows 11 (NTFS) |
| Python | 3.11.9 |
| PyTorch / CUDA | 2.6.0+cu124 |
| gsplat | 1.5.3 |
| GPU | NVIDIA GeForce RTX 4050 Laptop GPU (6 GB) |
| COLMAP | prebuilt Windows CUDA binary (`scripts/download_colmap.py` source) |
| Command | `python test/run_reconstruction.py --steps 3000` (vs default 6000 — 2× faster smoke run) |
| Total wall time | **11.2 min** |

## Checkpoint results

### Stage 1 — Ingest & QC
- 7/7 panoramas ingested, aspect 2:1, **0 flagged**, horizon levelled.

### Stage 2 — Crops
- 126 crops (18 per panorama: 6 yaws × 3 pitch rows) + binary masks + rig definition.

### Stage 3 — SfM (`sfm_report.json`)
- COLMAP global mapper on the anti-degenerate (filtered) match graph.
- **Panorama registration: 7/7 (100%)**
- Crops registered: see JSON; **sparse 3D points: 4,747**
- **Mean reprojection error: 0.78 px**

### Stage 4 — Metric scale & gravity alignment (`alignment_report.json`)
- Scale datum: camera height 1.50 m ± 0.05 m (scale factor 0.8128).
- **Floor-plane RMS: 2.02 cm** (target < 3 cm) — PASS.
- Door opening structure detected ≈ 2.05 m (matches `scale_refs.yaml` cross-check).
- Caveat: with the 2048-px sample captures the per-panorama height spread is
  larger than the full-resolution production run (±22% scale uncertainty);
  full-res originals tighten this. n.b. reported room extents/ceiling are
  conservative for this downsized smoke dataset.

### Stage 5 — 3DGS training (3,000-step override; default 6,000) (`metrics.json`)
- Trained on 90 crops, **held-out panorama `back_middle`** (18 crops) kept out.
- Train PSNR ≈ 20.5 dB; peak VRAM **0.82 GB / 6 GB budget**.
- Held-out (under-trained smoke run): PSNR 12.0 dB | SSIM 0.67 | LPIPS 0.60 —
  full-length runs (6000/30000 steps) substantially improve every metric.

### Stage 6 — Cleanup (`cleanup_report.json`)
- 12,577 → **10,699 Gaussians retained (85.1%)** after vertical/lateral/
  opacity/size/tripod-ghost filters.

### Stage 7 — Export
- `scene/visual/test_lod0.splat` **0.33 MiB** (budget ≤ 20 MiB) — PASS
- `scene/visual/test_lod1.splat` **0.16 MiB** (budget ≤ 10 MiB) — PASS
- `scene/manifest.json` + `scene/reports/*.json` generated.

## Note on other outputs

Stage 5 also writes part of its diagnostics relative to the production showcase
room (`reports/living/val_comparison_*.jpg`, `between_panos_path.jpg`) — that
hardcoding is inherited from the production pipeline; the room-agnostic
metrics/results used above land in `reports/test/`.
