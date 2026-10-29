#!/usr/bin/env python3
"""
Namma Space - Normal Estimation & Camera-Conjugate Orientation

Estimates local PCA surface normals for the point cloud using k-NN,
orients them towards the nearest panorama camera center, and exports
a standard PLY with (x, y, z, nx, ny, nz, red, green, blue) for
Screened Poisson Reconstruction.
"""

import os
import sys
import json
import time
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree

def estimate_and_orient_normals(
    in_ply_path: str = "scene/visual/living_cleaned.ply",
    out_ply_path: str = "data/processed/living/points_with_normals.ply",
    alignment_report_path: str = "reports/living/alignment_report.json",
    k_neighbors: int = 16,
    max_points: int = 120000
):
    print("=" * 60)
    print(" NAMMA SPACE - POINT NORMAL ESTIMATION & ORIENTATION")
    print(f" Input: {in_ply_path}")
    print(f" Output: {out_ply_path}")
    print("=" * 60)
    t0 = time.time()

    # 1. Load Camera Centers
    print("[1/4] Loading panorama camera centers...")
    with open(alignment_report_path, "r") as f:
        rep = json.load(f)
    
    cam_centers = []
    for name, xyz in rep.get("panoramas_metric_xyz", {}).items():
        cam_centers.append(xyz)
        print(f"  Camera {name:15s}: [{xyz[0]:6.2f}, {xyz[1]:6.2f}, {xyz[2]:6.2f}]")
    cam_centers = np.array(cam_centers, dtype=np.float32)

    # 2. Load Point Cloud
    print("[2/4] Reading point cloud from PLY...")
    with open(in_ply_path, "rb") as f:
        while True:
            line = f.readline().decode("ascii").strip()
            if line.startswith("element vertex"):
                N = int(line.split()[-1])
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
        data = np.fromfile(f, dtype=dtype, count=N)

    # Filter by opacity to retain solid surfaces
    mask = (data['opacity'] > 0.20)
    pts = np.stack([data['x'][mask], data['y'][mask], data['z'][mask]], axis=-1).astype(np.float32)
    
    # Extract RGB colors
    r = np.clip((data['f_dc_0'][mask] * 0.28209479 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    g = np.clip((data['f_dc_1'][mask] * 0.28209479 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    b = np.clip((data['f_dc_2'][mask] * 0.28209479 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    colors = np.stack([r, g, b], axis=-1)

    print(f"  Loaded {N:,} total points; {len(pts):,} passed opacity threshold.")

    # Spatial decimation if needed for clean Poisson octree (2.5cm voxel filter)
    voxel_size = 0.025 # 2.5 cm
    indices = np.floor(pts / voxel_size).astype(np.int32)
    unique_idx, inv = np.unique(indices, axis=0, return_inverse=True)
    counts = np.bincount(inv)

    dense_mask = counts >= 2
    valid_u_idx = np.where(dense_mask)[0]

    decim_pts = np.zeros((len(valid_u_idx), 3), dtype=np.float32)
    decim_colors = np.zeros((len(valid_u_idx), 3), dtype=np.float32)
    for i in range(3):
        decim_pts[:, i] = (np.bincount(inv, weights=pts[:, i]))[valid_u_idx] / counts[valid_u_idx]
        decim_colors[:, i] = (np.bincount(inv, weights=colors[:, i]))[valid_u_idx] / counts[valid_u_idx]

    decim_colors = np.clip(decim_colors, 0, 255).astype(np.uint8)
    print(f"  Voxel downsampling to 2.5cm: {len(decim_pts):,} clean surface points.")

    pts = decim_pts
    colors = decim_colors

    # 3. Compute k-NN and PCA Normals
    print(f"[3/4] Estimating surface normals (k={k_neighbors} neighbors)...")
    tree = cKDTree(pts)
    _, idxs = tree.query(pts, k=k_neighbors, workers=-1)

    # Covariance per point
    neighbors = pts[idxs] # (N, k, 3)
    means = neighbors.mean(axis=1, keepdims=True)
    diffs = neighbors - means
    cov = np.einsum('nki,nkj->nij', diffs, diffs) / float(k_neighbors)

    # Smallest eigenvalue eigenvector gives normal
    vals, vecs = np.linalg.eigh(cov)
    normals = vecs[:, :, 0] # (N, 3)

    # Find nearest camera center for each point
    cam_tree = cKDTree(cam_centers)
    _, nearest_cam_idx = cam_tree.query(pts)
    nearest_cams = cam_centers[nearest_cam_idx] # (N, 3)

    # Orient normal towards nearest camera (dot product > 0)
    view_dirs = nearest_cams - pts # from point to camera
    dots = np.einsum('ni,ni->n', normals, view_dirs)
    flip = dots < 0
    normals[flip] *= -1.0

    # Normalize to strictly unit length
    norms = np.linalg.norm(normals, axis=-1, keepdims=True)
    norms[norms < 1e-6] = 1.0
    normals /= norms

    print(f"  Normals computed & oriented towards {len(cam_centers)} cameras in {time.time()-t0:.2f}s.")

    # 4. Write binary PLY with positions, normals, and colors
    print(f"[4/4] Writing oriented point cloud to {out_ply_path}...")
    os.makedirs(os.path.dirname(out_ply_path), exist_ok=True)
    
    header = (
        f"ply\n"
        f"format binary_little_endian 1.0\n"
        f"element vertex {len(pts)}\n"
        f"property float x\n"
        f"property float y\n"
        f"property float z\n"
        f"property float nx\n"
        f"property float ny\n"
        f"property float nz\n"
        f"property uchar red\n"
        f"property uchar green\n"
        f"property uchar blue\n"
        f"end_header\n"
    ).encode("ascii")

    out_dtype = np.dtype([
        ('x', 'f4'), ('y', 'f4'), ('z', 'f4'),
        ('nx', 'f4'), ('ny', 'f4'), ('nz', 'f4'),
        ('r', 'u1'), ('g', 'u1'), ('b', 'u1')
    ])
    
    out_data = np.empty(len(pts), dtype=out_dtype)
    out_data['x'] = pts[:, 0]
    out_data['y'] = pts[:, 1]
    out_data['z'] = pts[:, 2]
    out_data['nx'] = normals[:, 0]
    out_data['ny'] = normals[:, 1]
    out_data['nz'] = normals[:, 2]
    out_data['r'] = colors[:, 0]
    out_data['g'] = colors[:, 1]
    out_data['b'] = colors[:, 2]

    with open(out_ply_path, "wb") as f:
        f.write(header)
        f.write(out_data.tobytes())

    print(f"  Exported {len(pts):,} points with oriented normals ({os.path.getsize(out_ply_path)/(1024*1024):.2f} MB).")
    print(f"  Step 1 completed in {time.time()-t0:.2f} seconds.")
    return out_ply_path

if __name__ == "__main__":
    estimate_and_orient_normals()
