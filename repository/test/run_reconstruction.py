#!/usr/bin/env python3
"""
Epic Space - Sample-Data Test Reconstruction (Stages 1-7)

Reconstructs a metric, gravity-aligned 3D Gaussian Splat scene from the seven
sample equirectangular panoramas shipped in test/pano/. This is the repository's
end-to-end smoke test: if it completes, the repository is complete and runnable.

Usage (run from anywhere; the script changes to the repository root itself):

    python test/run_reconstruction.py                 # run ALL stages (1-7)
    python test/run_reconstruction.py --stages 1,2    # run a subset (stage numbers)
    python test/run_reconstruction.py --steps 2000    # override train steps

Stages executed (room name: "test", config: configs/test_project.yaml):

    1  ingest   - QC of the 7 sample panoramas          -> reports/test/
    2  crops    - 126 perspective crops + binary masks  -> data/processed/test/
    3  sfm      - COLMAP global/incremental SfM         -> data/processed/test/sparse/
    4  scale    - metric scale (1.50 m) + gravity align -> data/processed/test/sparse_metric/
    5  train    - 3DGS training (default 6000 steps)    -> data/processed/test/splat_trained.ply
    6  cleanup  - floater / volume pruning              -> data/processed/test/splat_cleaned.ply
    7  export   - scene/manifest.json + LOD0/LOD1 splat -> scene/

Sample data staging: this script copies test/pano/*.jpg (and test/scale_refs.yaml)
into data/raw/test/pano/, the directory layout every stage expects
(data/raw/<room>/pano). The copies are what the pipeline actually consumes;
test/pano remains the committed source of truth.
"""

import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
ROOM = "test"
BASE_CONFIG = "configs/test_project.yaml"

# stage number -> (name, module, function)
STAGE_TABLE = {
    1: ("ingest", "stage1_qc", "run_stage1_qc"),
    2: ("crops", "stage2_crops", "run_stage2_crops"),
    3: ("sfm", "stage3_sfm", "run_stage3_sfm"),
    4: ("scale", "stage4_scale", "run_stage4_scale"),
    5: ("train", "stage5_train", "run_stage5_train"),
    6: ("cleanup", "stage6_cleanup", "run_stage6_cleanup"),
    7: ("export", "stage7_export", "run_stage7_export"),
}


def prepare_sample_data() -> int:
    """Copy the committed sample data into the pipeline input layout."""
    src_pano = REPO_ROOT / "test" / "pano"
    dst_pano = REPO_ROOT / "data" / "raw" / ROOM / "pano"
    dst_pano.mkdir(parents=True, exist_ok=True)

    panos = sorted(src_pano.glob("*.jpg"))
    if not panos:
        print(f"[FATAL] No sample panoramas found in {src_pano}")
        return 1
    for p in panos:
        shutil.copy2(p, dst_pano / p.name)

    refs = REPO_ROOT / "test" / "scale_refs.yaml"
    if refs.is_file():
        shutil.copy2(refs, REPO_ROOT / "data" / "raw" / ROOM / "scale_refs.yaml")

    print(f"[OK] Staged {len(panos)} sample panoramas -> data/raw/{ROOM}/pano/")
    return 0


def make_steps_override(steps: int) -> str:
    """Write configs/test_project_override.yaml with train_steps replaced."""
    src = REPO_ROOT / BASE_CONFIG
    text = src.read_text(encoding="utf-8")
    lines = []
    replaced = False
    for line in text.splitlines():
        if line.strip().startswith("train_steps:"):
            lines.append(f"train_steps: {int(steps)}   # overridden via --steps")
            replaced = True
        else:
            lines.append(line)
    if not replaced:
        lines.append(f"train_steps: {int(steps)}")
    dst = REPO_ROOT / "configs" / "test_project_override.yaml"
    dst.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return str(dst.relative_to(REPO_ROOT))


def precheck(stages, config_path) -> bool:
    """Warn early about environment problems relevant to the requested stages."""
    ok = True
    if 3 in stages:
        sys.path.insert(0, str(SCRIPTS_DIR))
        from stage3_sfm import get_colmap_bin

        try:
            bin_path = get_colmap_bin()
            print(f"[OK] COLMAP found: {bin_path}")
        except FileNotFoundError:
            print("[MISSING] COLMAP binary not found.")
            print("          Install it with:  python scripts/download_colmap.py")
            print("          (or apt install colmap on Ubuntu)")
            ok = False
    if 5 in stages or 6 in stages:
        try:
            import torch

            if not torch.cuda.is_available():
                print("[MISSING] CUDA GPU not available - training (stage 5) needs one.")
                ok = False
            else:
                print(f"[OK] CUDA GPU: {torch.cuda.get_device_name(0)}")
        except ImportError:
            print("[MISSING] PyTorch not installed (pip install -r requirements.txt).")
            ok = False
    return ok


def print_summary() -> None:
    """Report the key artifacts produced by the test reconstruction."""
    probes = [
        ("Stage 1 QC report",            REPO_ROOT / "reports" / ROOM / "capture_stats.json"),
        ("Stage 3 SfM report",           REPO_ROOT / "reports" / ROOM / "sfm_report.json"),
        ("Stage 4 alignment report",     REPO_ROOT / "reports" / ROOM / "alignment_report.json"),
        ("Stage 5 training metrics",     REPO_ROOT / "reports" / ROOM / "metrics.json"),
        ("Stage 6 cleaned Gaussians",    REPO_ROOT / "data" / "processed" / ROOM / "splat_cleaned.ply"),
        ("Scene manifest",               REPO_ROOT / "scene" / "manifest.json"),
        ("LOD0 splat (full quality)",    REPO_ROOT / "scene" / "visual" / f"{ROOM}_lod0.splat"),
        ("LOD1 splat (mobile LOD)",      REPO_ROOT / "scene" / "visual" / f"{ROOM}_lod1.splat"),
    ]
    print("\n" + "=" * 72)
    print(" TEST RECONSTRUCTION ARTIFACTS")
    print("=" * 72)
    for label, path in probes:
        if path.is_file():
            size_mb = path.stat().st_size / (1024 * 1024)
            print(f"  [OK] {label:<28} {path.relative_to(REPO_ROOT)}  ({size_mb:.2f} MB)")
        else:
            print(f"  [--] {label:<28} not produced (skipped stage?)")
    print("=" * 72)


def main() -> int:
    if str(REPO_ROOT) != os.getcwd():
        os.chdir(REPO_ROOT)  # stages resolve data/, configs/, reports/ relative to repo root

    parser = argparse.ArgumentParser(description="Epic Space sample-data test reconstruction")
    parser.add_argument("--stages", type=str, default="all",
                        help="Comma-separated stage numbers (e.g. 1,2,3) or 'all'")
    parser.add_argument("--steps", type=int, default=None,
                        help="Override train_steps (stage 5) for a faster run")
    args = parser.parse_args()

    if args.stages.strip().lower() == "all":
        stages = sorted(STAGE_TABLE)
    else:
        try:
            stages = sorted({int(s) for s in args.stages.split(",") if s.strip()})
        except ValueError:
            print(f"[FATAL] Unparsable --stages value: {args.stages}")
            return 1
        invalid = [s for s in stages if s not in STAGE_TABLE]
        if invalid:
            print(f"[FATAL] Unknown stage number(s): {invalid}. Valid: 1-7.")
            return 1

    config = BASE_CONFIG
    if args.steps:
        config = make_steps_override(args.steps)
        print(f"[OK] train_steps overridden to {args.steps} via {config}")

    print("=" * 72)
    print(" EPIC SPACE - SAMPLE-DATA TEST RECONSTRUCTION")
    print(f" Repository root : {REPO_ROOT}")
    print(f" Room            : {ROOM}")
    print(f" Config          : {config}")
    print(f" Stages          : {', '.join(f'{s}({STAGE_TABLE[s][0]})' for s in stages)}")
    print("=" * 72)

    if not precheck(stages, config):
        print("\n[FATAL] Prechecks failed - fix the issues above and re-run.")
        return 1

    if prepare_sample_data() != 0:
        return 1

    # Load sample data stats for the progress banner
    stats_file = REPO_ROOT / "reports" / ROOM / "capture_stats.json"
    t_start = time.time()
    results = {}

    for stage_num in stages:
        name, module_name, func_name = STAGE_TABLE[stage_num]
        print(f"\n{'#' * 72}")
        print(f"###  STAGE {stage_num} - {name.upper()}  (room: {ROOM})")
        print(f"{'#' * 72}\n")

        sys.path.insert(0, str(SCRIPTS_DIR))
        try:
            module = __import__(module_name)
            run = getattr(module, func_name)
        except ImportError as e:
            print(f"[FATAL] Could not import {module_name}: {e}")
            return 1

        t_stage = time.time()
        try:
            run(ROOM, config)
        except Exception as e:
            print(f"\n[FATAL] Stage {stage_num} ({name}) raised: {e}")
            results[stage_num] = ("FAIL", time.time() - t_stage)
            print_summary()
            return 1
        results[stage_num] = ("PASS", time.time() - t_stage)
        print(f"\n[OK] Stage {stage_num} ({name}) finished in {time.time() - t_stage:.1f} s")
        if stage_num == 1 and stats_file.is_file():
            report = json.loads(stats_file.read_text(encoding="utf-8"))
            flags = [p["filename"] for p in report["panoramas"] if p["status"] != "PASS"]
            print(f"[INFO] QC: {report['flagged_panoramas_count']} flagged panorama(s)"
                  + (f": {flags}" if flags else ""))

    total_s = time.time() - t_start
    print(f"\n[OK] Requested stages completed in {total_s / 60:.1f} min")
    print_summary()
    return 0


if __name__ == "__main__":
    sys.exit(main())
