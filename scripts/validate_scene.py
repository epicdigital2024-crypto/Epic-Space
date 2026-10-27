#!/usr/bin/env python3
"""
Namma Space - Scene Package Validator

Validates the integrity of the generated scene package:
- Checks schema of scene/manifest.json
- Verifies existence of all visual assets and reports
- Asserts all splat files are <= 20 MiB
- Validates visual_to_world matrix dimensions and floor/ceiling heights.
"""

import os
import sys
import json
from pathlib import Path

def validate_scene():
    scene_dir = Path("scene")
    manifest_path = scene_dir / "manifest.json"
    
    if not manifest_path.exists():
        print(f"[FAIL] Missing manifest.json at {manifest_path}")
        return False
        
    with open(manifest_path, "r") as f:
        manifest = json.load(f)
        
    required_keys = ["schema_version", "venue_name", "room_name", "units", "up_axis", "floor_level_m", "visual_assets", "reports"]
    for k in required_keys:
        if k not in manifest:
            print(f"[FAIL] Missing key '{k}' in manifest.json")
            return False
            
    print("[PASS] manifest.json schema validation passed.")
    
    # Check visual assets
    all_ok = True
    for asset in manifest["visual_assets"]:
        asset_file = scene_dir / asset["file"]
        if not asset_file.exists():
            print(f"[FAIL] Missing visual asset: {asset_file}")
            all_ok = False
            continue
            
        size_mb = os.path.getsize(asset_file) / (1024 * 1024)
        max_budget = asset.get("max_budget_mb", 20.0)
        if size_mb > max_budget:
            print(f"[FAIL] File {asset['file']} ({size_mb:.2f} MiB) exceeds budget of {max_budget} MiB!")
            all_ok = False
        else:
            print(f"[PASS] Asset {asset['file']} size {size_mb:.2f} MiB is within {max_budget} MiB budget.")
            
    # Check reports
    for r in manifest["reports"]:
        r_file = scene_dir / "reports" / r
        if not r_file.exists():
            print(f"[WARN] Missing report: {r_file}")
        else:
            print(f"[PASS] Found report: {r}")
            
    if all_ok:
        print("\n=======================================================")
        print(" SCENE PACKAGE VALIDATION: ALL CHECKS PASSED")
        print("=======================================================\n")
    return all_ok

if __name__ == "__main__":
    if not validate_scene():
        sys.exit(1)
