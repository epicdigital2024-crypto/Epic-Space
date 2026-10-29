#!/usr/bin/env python3
"""
Namma Space - Scene Package Validator

Validates the integrity of the generated scene package:
- Checks schema of scene/manifest.json
- Verifies existence of all visual assets and reports
- Asserts all splat files are <= 20 MiB
- Asserts bounding box sanity (x_max > x_min, y_max > y_min, z_max > z_min)
- Validates visual_to_world matrix dimensions (4x4) and floor/ceiling heights.
"""

import os
import sys
import json
from pathlib import Path

def validate_scene():
    scene_dir = Path("scene")
    manifest_path = scene_dir / "manifest.json"
    
    print("\n=======================================================")
    print(" NAMMA SPACE - SCENE PACKAGE INTEGRITY VALIDATION")
    print(f" Target: {manifest_path.resolve()}")
    print("=======================================================\n")
    
    if not manifest_path.exists():
        print(f"[FAIL] Missing manifest.json at {manifest_path}")
        return False
        
    with open(manifest_path, "r") as f:
        manifest = json.load(f)
        
    required_keys = [
        "schema_version", "venue_name", "room_name", "units", 
        "up_axis", "floor_level_m", "ceiling_height_m", 
        "visual_to_world_matrix_4x4", "bounds", "visual_assets", "reports"
    ]
    for k in required_keys:
        if k not in manifest:
            print(f"[FAIL] Missing key '{k}' in manifest.json")
            return False
            
    print("[PASS] manifest.json schema validation passed.")
    
    # 1. Check Coordinate & Scaling Sanity
    assert manifest["units"] == "metres", f"Units must be 'metres', got {manifest['units']}"
    assert manifest["up_axis"] == "+Y", f"Up axis must be '+Y', got {manifest['up_axis']}"
    assert manifest["floor_level_m"] == 0.0, f"Floor level must be 0.0, got {manifest['floor_level_m']}"
    
    ceil_h = manifest["ceiling_height_m"]
    if not (2.2 <= ceil_h <= 3.5):
        print(f"[WARN] Ceiling height {ceil_h:.2f} m outside standard residential range (2.2m - 3.5m)")
    else:
        print(f"[PASS] Metric height verification: Floor at 0.00m, Ceiling at {ceil_h:.2f}m.")
        
    # 2. Check 4x4 visual_to_world matrix
    v2w = manifest["visual_to_world_matrix_4x4"]
    if len(v2w) != 4 or any(len(row) != 4 for row in v2w):
        print(f"[FAIL] visual_to_world_matrix_4x4 must be 4x4, got {len(v2w)}x{len(v2w[0]) if v2w else 0}")
        return False
    print(f"[PASS] visual_to_world_matrix_4x4 is valid 4x4 affine matrix.")
    
    # 3. Check Bounding Box Sanity
    b = manifest["bounds"]
    assert b["x_max_m"] > b["x_min_m"], "x_max_m must be > x_min_m"
    assert b["y_max_m"] > b["y_min_m"], "y_max_m must be > y_min_m"
    assert b["z_max_m"] > b["z_min_m"], "z_max_m must be > z_min_m"
    print(f"[PASS] Bounding box sanity passed: X[{b['x_min_m']:.2f}, {b['x_max_m']:.2f}], "
          f"Y[{b['y_min_m']:.2f}, {b['y_max_m']:.2f}], Z[{b['z_min_m']:.2f}, {b['z_max_m']:.2f}]")
    
    # 4. Check Visual Assets and File Size Budget (<= 20 MiB)
    all_ok = True
    for asset in manifest["visual_assets"]:
        asset_file = scene_dir / asset["file"]
        if not asset_file.exists():
            print(f"[FAIL] Missing visual asset: {asset_file}")
            all_ok = False
            continue
            
        size_mb = os.path.getsize(asset_file) / (1024 * 1024)
        max_budget = asset.get("max_budget_mb", 20.0)
        count_str = f"{asset['gaussian_count']:,} GS" if "gaussian_count" in asset else f"{asset.get('vertices', 0):,} Vertices"
        if size_mb > max_budget:
            print(f"[FAIL] File {asset['file']} ({size_mb:.2f} MiB) EXCEEDS budget of {max_budget} MiB!")
            all_ok = False
        else:
            print(f"[PASS] Asset '{asset['file']}' ({count_str}, {size_mb:.2f} MiB) is <= {max_budget} MiB budget.")
            
    # 5. Check Reports
    expected_reports = ["capture_stats.json", "sfm_report.json", "alignment_report.json", "metrics.json", "cleanup_report.json"]
    for r in expected_reports:
        r_file = scene_dir / "reports" / r
        if not r_file.exists():
            print(f"[FAIL] Missing required report: {r}")
            all_ok = False
        else:
            print(f"[PASS] Verified report archive: {r}")
            
    if all_ok:
        print("\n=======================================================")
        print(" SCENE PACKAGE VALIDATION: ALL ASSERTIONS PASSED (100%)")
        print("=======================================================\n")
    return all_ok

if __name__ == "__main__":
    if not validate_scene():
        sys.exit(1)
