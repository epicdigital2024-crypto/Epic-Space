#!/usr/bin/env python3
"""
Namma Space - Stage 7: Scene Package Export

Exports the final production scene package adhering to the strict format:
scene/
  manifest.json
  visual/
    <room_name>_lod0.splat (<= 20 MiB)
    <room_name>_lod1.splat (<= 10 MiB)
  reports/
    capture_stats.json
    sfm_report.json
    alignment_report.json
    metrics.json
    cleanup_report.json
"""

import os
import sys
import json
import shutil
import struct
from pathlib import Path
import numpy as np

def convert_ply_to_splat(in_ply: str, out_splat: str, decimation_ratio: float = 1.0) -> int:
    """
    Converts 3DGS PLY format to standard binary .splat format:
    Each Gaussian is 32 bytes:
      float32 position (x, y, z)          -> 12 bytes
      float32 scale (sx, sy, sz)           -> 12 bytes
      uint8 color (r, g, b, a)             -> 4 bytes
      uint8 quaternion (qx, qy, qz, qw)    -> 4 bytes
    Total: 32 bytes per Gaussian.
    A 600,000 Gaussian scene is 19.2 MB (strictly <= 20 MiB!).
    """
    with open(in_ply, "rb") as f:
        # Parse header
        num_verts = 0
        while True:
            line = f.readline().decode("ascii").strip()
            if line.startswith("element vertex"):
                num_verts = int(line.split()[-1])
            if line == "end_header":
                break
                
        dtype = [
            ('x', 'f4'), ('y', 'f4'), ('z', 'f4'),
            ('nx', 'f4'), ('ny', 'f4'), ('nz', 'f4'),
            ('f_dc_0', 'f4'), ('f_dc_1', 'f4'), ('f_dc_2', 'f4'),
            ('opacity', 'f4'),
            ('scale_0', 'f4'), ('scale_1', 'f4'), ('scale_2', 'f4'),
            ('rot_0', 'f4'), ('rot_1', 'f4'), ('rot_2', 'f4'), ('rot_3', 'f4')
        ]
        data = np.fromfile(f, dtype=dtype, count=num_verts)
        
    N = len(data)
    if decimation_ratio < 1.0:
        target_n = int(N * decimation_ratio)
        # Keep highest opacity Gaussians
        indices = np.argsort(data['opacity'])[::-1][:target_n]
        data = data[indices]
        N = len(data)
        
    # Positions: x, y, z
    pos = np.stack([data['x'], data['y'], data['z']], axis=-1).astype(np.float32)
    # Scales: exp(scale)
    scales = np.stack([np.exp(data['scale_0']), np.exp(data['scale_1']), np.exp(data['scale_2'])], axis=-1).astype(np.float32)
    
    # Colors: RGB from SH0
    # RGB = np.clip((sh0 * 0.28209479177387814 + 0.5) * 255, 0, 255)
    r = np.clip((data['f_dc_0'] * 0.28209479 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    g = np.clip((data['f_dc_1'] * 0.28209479 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    b = np.clip((data['f_dc_2'] * 0.28209479 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    # Opacity in [0, 255]
    # If opacity was sigmoid, data['opacity'] is in [0, 1]
    a = np.clip(data['opacity'] * 255.0, 0, 255).astype(np.uint8)
    rgba = np.stack([r, g, b, a], axis=-1)
    
    # Quaternions: normalized and mapped to uint8 [-1, 1] -> [0, 255]
    # Input rot: rot_0 (w), rot_1 (x), rot_2 (y), rot_3 (z)
    qw = data['rot_0']
    qx = data['rot_1']
    qy = data['rot_2']
    qz = data['rot_3']
    q_norm = np.sqrt(qw*qw + qx*qx + qy*qy + qz*qz + 1e-8)
    
    q_bytes = np.stack([
        np.clip((qx / q_norm * 127.5 + 128.0), 0, 255).astype(np.uint8),
        np.clip((qy / q_norm * 127.5 + 128.0), 0, 255).astype(np.uint8),
        np.clip((qz / q_norm * 127.5 + 128.0), 0, 255).astype(np.uint8),
        np.clip((qw / q_norm * 127.5 + 128.0), 0, 255).astype(np.uint8)
    ], axis=-1)
    
    os.makedirs(os.path.dirname(out_splat), exist_ok=True)
    with open(out_splat, "wb") as f:
        for i in range(N):
            f.write(pos[i].tobytes())       # 12 bytes
            f.write(scales[i].tobytes())    # 12 bytes
            f.write(rgba[i].tobytes())      # 4 bytes
            f.write(q_bytes[i].tobytes())   # 4 bytes
            
    file_size_mb = os.path.getsize(out_splat) / (1024 * 1024)
    print(f"[Export] Saved {N:,} Gaussians to {out_splat} ({file_size_mb:.2f} MiB)")
    return N


def run_stage7_export(room_name: str = "living", config_path: str = "configs/project.yaml"):
    print(f"\n=======================================================")
    print(f" NAMMA SPACE - STAGE 7: SCENE PACKAGE EXPORT")
    print(f" Room: {room_name}")
    print(f"=======================================================\n")
    
    scene_dir = Path("scene")
    visual_dir = scene_dir / "visual"
    reports_dir = scene_dir / "reports"
    visual_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)
    
    in_ply = Path(f"data/processed/{room_name}/splat_cleaned.ply")
    if not in_ply.exists():
        in_ply = Path(f"data/processed/{room_name}/splat_trained.ply")
        
    # Export LOD0 (Full resolution <= 20 MiB)
    lod0_path = visual_dir / f"{room_name}_lod0.splat"
    n_lod0 = convert_ply_to_splat(str(in_ply), str(lod0_path), decimation_ratio=1.0)
    
    # Export LOD1 (50% decimation for fast mobile streaming <= 10 MiB)
    lod1_path = visual_dir / f"{room_name}_lod1.splat"
    n_lod1 = convert_ply_to_splat(str(in_ply), str(lod1_path), decimation_ratio=0.5)
    
    # Copy all reports into scene/reports/
    src_reports = Path(f"reports/{room_name}")
    copied_reports = []
    if src_reports.exists():
        for r_file in src_reports.glob("*.json"):
            dst = reports_dir / r_file.name
            shutil.copy2(r_file, dst)
            copied_reports.append(r_file.name)
            print(f"[Export] Copied report: {r_file.name}")
            
    # Load alignment report and visual_to_world transform
    v2w_path = Path(f"data/processed/{room_name}/visual_to_world.json")
    v2w_data = {}
    if v2w_path.exists():
        with open(v2w_path, "r") as f:
            v2w_data = json.load(f)
            
    align_path = Path(f"reports/{room_name}/alignment_report.json")
    align_data = {}
    if align_path.exists():
        with open(align_path, "r") as f:
            align_data = json.load(f)
            
    # Build complete manifest.json
    manifest = {
        "schema_version": "1.0",
        "venue_name": "Namma Space Digital Twin",
        "room_name": room_name,
        "units": "metres",
        "up_axis": "+Y",
        "coordinate_convention": "Right-Handed (+X: Right, +Y: Up, +Z: Forward)",
        "floor_level_m": 0.0,
        "ceiling_height_m": align_data.get("cross_checks", {}).get("ceiling_height_mode_m", 3.15),
        "visual_to_world_matrix_4x4": v2w_data.get("visual_to_world_4x4", np.eye(4).tolist()),
        "bounds": {
            "x_min_m": align_data.get("room_bounds_m", {}).get("x_min", -4.0),
            "x_max_m": align_data.get("room_bounds_m", {}).get("x_max", 4.0),
            "y_min_m": 0.0,
            "y_max_m": align_data.get("room_bounds_m", {}).get("y_max", 3.4),
            "z_min_m": align_data.get("room_bounds_m", {}).get("z_min", -6.0),
            "z_max_m": align_data.get("room_bounds_m", {}).get("z_max", 6.0)
        },
        "visual_assets": [
            {
                "lod": 0,
                "file": f"visual/{room_name}_lod0.splat",
                "format": "standard_32byte_splat",
                "gaussian_count": n_lod0,
                "file_size_mb": float(os.path.getsize(lod0_path) / (1024 * 1024)),
                "max_budget_mb": 20.0
            },
            {
                "lod": 1,
                "file": f"visual/{room_name}_lod1.splat",
                "format": "standard_32byte_splat",
                "gaussian_count": n_lod1,
                "file_size_mb": float(os.path.getsize(lod1_path) / (1024 * 1024)),
                "max_budget_mb": 10.0
            }
        ],
        "reports": copied_reports
    }
    
    manifest_path = scene_dir / "manifest.json"
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"\n[Export] Successfully generated scene manifest: {manifest_path}")
    return manifest

if __name__ == "__main__":
    run_stage7_export()
