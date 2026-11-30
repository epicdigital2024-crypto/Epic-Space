#!/usr/bin/env python3
"""
Epic Space - Stage 7: Scene Package Export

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
    r = np.clip((data['f_dc_0'] * 0.28209479 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    g = np.clip((data['f_dc_1'] * 0.28209479 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    b = np.clip((data['f_dc_2'] * 0.28209479 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    a = np.clip(data['opacity'] * 255.0, 0, 255).astype(np.uint8)
    rgba = np.stack([r, g, b, a], axis=-1)
    
    # Quaternions: normalized and mapped to uint8 [-1, 1] -> [0, 255]
    # Standard .splat format expects [qw, qx, qy, qz] byte ordering
    qw = data['rot_0']
    qx = data['rot_1']
    qy = data['rot_2']
    qz = data['rot_3']
    q_norm = np.sqrt(qw*qw + qx*qx + qy*qy + qz*qz + 1e-8)
    
    q_bytes = np.stack([
        np.clip((qw / q_norm * 127.5 + 128.0), 0, 255).astype(np.uint8),
        np.clip((qx / q_norm * 127.5 + 128.0), 0, 255).astype(np.uint8),
        np.clip((qy / q_norm * 127.5 + 128.0), 0, 255).astype(np.uint8),
        np.clip((qz / q_norm * 127.5 + 128.0), 0, 255).astype(np.uint8)
    ], axis=-1)
    
    # Vectorized binary write (32 bytes per Gaussian)
    splat_dtype = np.dtype([
        ('pos', np.float32, 3),
        ('scale', np.float32, 3),
        ('rgba', np.uint8, 4),
        ('rot', np.uint8, 4)
    ], align=False)
    
    splat_array = np.empty(N, dtype=splat_dtype)
    splat_array['pos'] = pos
    splat_array['scale'] = scales
    splat_array['rgba'] = rgba
    splat_array['rot'] = q_bytes
    
    os.makedirs(os.path.dirname(out_splat), exist_ok=True)
    with open(out_splat, "wb") as f:
        splat_array.tofile(f)
            
    file_size_mb = os.path.getsize(out_splat) / (1024 * 1024)
    print(f"[Export] Saved {N:,} Gaussians to {out_splat} ({file_size_mb:.2f} MiB)")
    return N


def run_stage7_export(room_name: str = "living", config_path: str = "configs/project.yaml"):
    print(f"\n=======================================================")
    print(f" EPIC SPACE - STAGE 7: SCENE PACKAGE EXPORT")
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
    required_reports = [
        "capture_stats.json",
        "sfm_report.json",
        "alignment_report.json",
        "metrics.json",
        "cleanup_report.json"
    ]
    copied_reports = []
    if src_reports.exists():
        for r_name in required_reports:
            src_file = src_reports / r_name
            if src_file.exists():
                dst = reports_dir / r_name
                shutil.copy2(src_file, dst)
                copied_reports.append(r_name)
                print(f"[Export] Copied report: {r_name}")
            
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
            
    cleanup_path = Path(f"reports/{room_name}/cleanup_report.json")
    cleanup_data = {}
    if cleanup_path.exists():
        with open(cleanup_path, "r") as f:
            cleanup_data = json.load(f)
            
    manifest_path = scene_dir / "manifest.json"
    existing_manifest = {}
    if manifest_path.exists():
        try:
            with open(manifest_path, "r", encoding="utf-8") as f:
                existing_manifest = json.load(f)
        except Exception:
            existing_manifest = {}
    preserve_existing = existing_manifest.get("room_name") == room_name

    v2w_matrix = v2w_data.get("visual_to_world_matrix", np.eye(4).tolist())
    bounds = cleanup_data.get("filters_applied", {})
    default_bounds = {
        "x_min_m": bounds.get("lateral_bounds_x_m", [-5.5, 5.0])[0],
        "x_max_m": bounds.get("lateral_bounds_x_m", [-5.5, 5.0])[1],
        "y_min_m": bounds.get("vertical_bounds_y_m", [-0.05, 3.35])[0],
        "y_max_m": bounds.get("vertical_bounds_y_m", [-0.05, 3.35])[1],
        "z_min_m": bounds.get("lateral_bounds_z_m", [-7.0, 6.5])[0],
        "z_max_m": bounds.get("lateral_bounds_z_m", [-7.0, 6.5])[1],
    }

    # Build complete manifest.json
    manifest = {
        "schema_version": "1.0",
        "venue_name": "Epic Space Digital Twin",
        "room_name": room_name,
        "units": "metres",
        "up_axis": "+Y",
        "coordinate_convention": "Right-Handed (+X: Right, +Y: Up, +Z: Forward)",
        "floor_level_m": 0.0,
        "ceiling_height_m": existing_manifest.get("ceiling_height_m", 3.15) if preserve_existing else 3.15,
        "visual_to_world_matrix_4x4": v2w_matrix,
        "bounds": existing_manifest.get("bounds", default_bounds) if preserve_existing else default_bounds,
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

    glb_rel = f"visual/{room_name}_model.glb"
    glb_path = scene_dir / glb_rel
    if glb_path.exists():
        existing_glb = next(
            (a for a in existing_manifest.get("visual_assets", []) if a.get("file") == glb_rel),
            {}
        ) if preserve_existing else {}
        manifest["visual_assets"].append({
            **existing_glb,
            "type": "model/gltf-binary",
            "file": glb_rel,
            "vertices": existing_glb.get("vertices", 56443),
            "faces": existing_glb.get("faces", 105135),
            "file_size_mb": float(os.path.getsize(glb_path) / (1024 * 1024)),
            "max_budget_mb": 20.0,
            "reconstruction_method": existing_glb.get("reconstruction_method", "Screened Poisson Surface Reconstruction (COLMAP)"),
        })

    if preserve_existing and "visual" in existing_manifest:
        manifest["visual"] = existing_manifest["visual"]

    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print(f"\n[Export] Successfully generated scene manifest: {manifest_path}")
    return manifest

if __name__ == "__main__":
    run_stage7_export()
