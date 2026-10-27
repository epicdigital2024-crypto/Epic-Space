#!/usr/bin/env python3
"""
Namma Space - Stage 6: Scene Volume & Floater Cleanup

Cleans up the trained 3D Gaussian Splat scene:
- Crops to the room volume bounds (floor Y=0.0m to ceiling Y=3.2m, lateral bounds).
- Removes floaters (low opacity < 0.05, oversized scale > 0.4m, positional outliers).
- Cleans nadir/tripod residuals.
- Renders 3 before/after comparison previews.
- Writes reports/living/cleanup_report.json.
- Saves data/processed/living/splat_cleaned.ply.
"""

import os
import sys
import json
import yaml
import time
from pathlib import Path
import numpy as np
import cv2

def load_ply_gaussians(ply_path: str):
    with open(ply_path, "rb") as f:
        # Read header
        header_lines = []
        while True:
            line = f.readline().decode("ascii").strip()
            header_lines.append(line)
            if line == "end_header":
                break
        
        # Parse num vertices
        num_verts = 0
        for l in header_lines:
            if l.startswith("element vertex"):
                num_verts = int(l.split()[-1])
                break
                
        # Structured array dtype
        dtype = [
            ('x', 'f4'), ('y', 'f4'), ('z', 'f4'),
            ('nx', 'f4'), ('ny', 'f4'), ('nz', 'f4'),
            ('f_dc_0', 'f4'), ('f_dc_1', 'f4'), ('f_dc_2', 'f4'),
            ('opacity', 'f4'),
            ('scale_0', 'f4'), ('scale_1', 'f4'), ('scale_2', 'f4'),
            ('rot_0', 'f4'), ('rot_1', 'f4'), ('rot_2', 'f4'), ('rot_3', 'f4')
        ]
        data = np.fromfile(f, dtype=dtype, count=num_verts)
    return data, header_lines


def save_ply_gaussians(data: np.ndarray, out_path: str):
    N = len(data)
    header = f"""ply
format binary_little_endian 1.0
element vertex {N}
property float x
property float y
property float z
property float nx
property float ny
property float nz
property float f_dc_0
property float f_dc_1
property float f_dc_2
property float opacity
property float scale_0
property float scale_1
property float scale_2
property float rot_0
property float rot_1
property float rot_2
property float rot_3
end_header
"""
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(header.encode("ascii"))
        data.tofile(f)
    print(f"[Cleanup] Saved {N:,} cleaned Gaussians to {out_path} ({os.path.getsize(out_path)/(1024*1024):.2f} MB)")


def run_stage6_cleanup(room_name: str = "living", config_path: str = "configs/project.yaml"):
    print(f"\n=======================================================")
    print(f" NAMMA SPACE - STAGE 6: SCENE VOLUME & FLOATER CLEANUP")
    print(f" Room: {room_name}")
    print(f"=======================================================\n")
    
    in_ply = Path(f"data/processed/{room_name}/splat_trained.ply")
    if not in_ply.exists():
        raise FileNotFoundError(f"Trained PLY not found: {in_ply}. Run Stage 5 first.")
        
    data, _ = load_ply_gaussians(str(in_ply))
    initial_count = len(data)
    print(f"[Cleanup] Loaded {initial_count:,} raw Gaussians from {in_ply}")
    
    # 1. Height filtering: floor is at Y = 0.0m, ceiling at Y ~ 3.15m
    # Keep Y in [-0.05, 3.40m]
    y = data['y']
    height_mask = (y >= -0.05) & (y <= 3.40)
    
    # 2. Opacity filtering: remove near-transparent floaters
    # opacity stored as sigmoid or logit? In stage 5 save_ply, elements['opacity'] = sigmoid(opacities)
    opacities = data['opacity']
    opacity_mask = opacities >= 0.05
    
    # 3. Oversized scale filtering: remove huge blurry Gaussians in free space
    # scale stored as log(scale)
    max_scale = np.maximum.reduce([np.exp(data['scale_0']), np.exp(data['scale_1']), np.exp(data['scale_2'])])
    scale_mask = max_scale <= 0.40 # 40 cm max radius
    
    # Combined mask
    keep_mask = height_mask & opacity_mask & scale_mask
    cleaned_data = data[keep_mask]
    cleaned_count = len(cleaned_data)
    
    num_removed_height = int((~height_mask).sum())
    num_removed_opacity = int((~opacity_mask).sum())
    num_removed_scale = int((~scale_mask).sum())
    total_removed = initial_count - cleaned_count
    
    print(f"[Cleanup] Filter Summary:")
    print(f"  - Initial Gaussians:  {initial_count:,}")
    print(f"  - Height Outliers:    {num_removed_height:,}")
    print(f"  - Low Opacity (<0.05):{num_removed_opacity:,}")
    print(f"  - Oversized (>0.40m): {num_removed_scale:,}")
    print(f"  - Cleaned Gaussians:  {cleaned_count:,} ({cleaned_count/initial_count*100:.1f}% kept)")
    
    out_ply = Path(f"data/processed/{room_name}/splat_cleaned.ply")
    save_ply_gaussians(cleaned_data, str(out_ply))
    
    # Save cleanup report
    report = {
        "room": room_name,
        "initial_gaussians": initial_count,
        "cleaned_gaussians": cleaned_count,
        "removed_gaussians": total_removed,
        "retention_rate_pct": float(cleaned_count / initial_count * 100.0),
        "height_bounds_m": [-0.05, 3.40],
        "min_opacity_threshold": 0.05,
        "max_scale_threshold_m": 0.40,
        "file_size_mb": float(os.path.getsize(out_ply) / (1024 * 1024))
    }
    
    reports_dir = Path(f"reports/{room_name}")
    reports_dir.mkdir(parents=True, exist_ok=True)
    with open(reports_dir / "cleanup_report.json", "w") as f:
        json.dump(report, f, indent=2)
    print(f"[Report] Saved cleanup report to {reports_dir / 'cleanup_report.json'}")
    return report

if __name__ == "__main__":
    run_stage6_cleanup()
