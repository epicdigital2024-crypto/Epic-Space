#!/usr/bin/env python3
"""
Namma Space - 3D Polygonal Surface Mesh Model Generator

Reconstructs a solid 3D polygonal surface mesh (.glb) from the cleaned
Gaussian Splats point cloud, applying alpha shapes, Taubin smoothing,
and vertex normal estimation for realistic 3D viewing.
"""

import os
import sys
import json
import time
from pathlib import Path
import numpy as np
from scipy.spatial import Delaunay
import trimesh

def create_surface_mesh(
    ply_path: str = "scene/visual/living_cleaned.ply",
    out_glb_path: str = "scene/visual/living_model.glb",
    voxel_size: float = 0.045, # 4.5 cm
    min_points_per_voxel: int = 2,
    alpha: float = 0.14, # 14 cm circumradius threshold
    smooth_iterations: int = 4
):
    print("=" * 60)
    print(" NAMMA SPACE - 3D SURFACE MESH GENERATION")
    print(f" Source: {ply_path}")
    print(f" Output: {out_glb_path}")
    print("=" * 60)

    t_start = time.time()
    
    # 1. Parse PLY
    print("[1/5] Loading point cloud from PLY...")
    with open(ply_path, "rb") as f:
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

    # 2. Extract and filter points
    mask = data['opacity'] > 0.20
    pts = np.stack([data['x'][mask], data['y'][mask], data['z'][mask]], axis=-1)
    r = np.clip((data['f_dc_0'][mask] * 0.28209479 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    g = np.clip((data['f_dc_1'][mask] * 0.28209479 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    b = np.clip((data['f_dc_2'][mask] * 0.28209479 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    colors = np.stack([r, g, b, np.full_like(r, 255)], axis=-1)

    print(f"  Loaded {N:,} Gaussians, {len(pts):,} passed opacity filter.")

    # 3. Voxel grid downsampling
    print(f"[2/5] Voxel downsampling (grid size = {voxel_size*100:.1f} cm)...")
    indices = np.floor(pts / voxel_size).astype(np.int32)
    unique_idx, inv = np.unique(indices, axis=0, return_inverse=True)
    counts = np.bincount(inv)

    dense_mask = counts >= min_points_per_voxel
    valid_u_idx = np.where(dense_mask)[0]

    down_pts = np.zeros((len(valid_u_idx), 3), dtype=np.float32)
    down_colors = np.zeros((len(valid_u_idx), 4), dtype=np.float32)

    for i in range(3):
        down_pts[:, i] = (np.bincount(inv, weights=pts[:, i]))[valid_u_idx] / counts[valid_u_idx]
    for i in range(4):
        down_colors[:, i] = (np.bincount(inv, weights=colors[:, i]))[valid_u_idx] / counts[valid_u_idx]

    down_colors = np.clip(down_colors, 0, 255).astype(np.uint8)
    print(f"  Reduced to {len(down_pts):,} uniform surface vertices.")

    # 4. Delaunay tetrahedralization & Alpha Shape extraction
    print("[3/5] Computing 3D Delaunay tetrahedralization & Alpha Shape...")
    deln = Delaunay(down_pts)
    tets = deln.simplices

    # Circumradius computation
    v0 = down_pts[tets[:, 0]]
    v1 = down_pts[tets[:, 1]] - v0
    v2 = down_pts[tets[:, 2]] - v0
    v3 = down_pts[tets[:, 3]] - v0
    M = np.stack([v1, v2, v3], axis=1)
    b = np.stack([np.sum(v1**2, axis=-1), np.sum(v2**2, axis=-1), np.sum(v3**2, axis=-1)], axis=-1)[:, :, None]
    dets = np.linalg.det(M)
    valid = np.abs(dets) > 1e-8
    M_inv = np.linalg.inv(M[valid])
    c = 0.5 * (M_inv @ b[valid]).squeeze(-1)
    R = np.full(len(tets), np.inf)
    R[valid] = np.linalg.norm(c, axis=-1)

    keep_tets = tets[R < alpha]
    print(f"  Retained {len(keep_tets):,} / {len(tets):,} tetrahedra (alpha < {alpha*100:.1f} cm).")

    # Boundary triangles (faces that belong to exactly 1 tetrahedron)
    faces = np.concatenate([
        keep_tets[:, [0, 1, 2]],
        keep_tets[:, [0, 1, 3]],
        keep_tets[:, [0, 2, 3]],
        keep_tets[:, [1, 2, 3]]
    ], axis=0)
    sorted_faces = np.sort(faces, axis=1)
    _, idx, cnt = np.unique(sorted_faces, axis=0, return_index=True, return_counts=True)
    surf_faces = faces[idx[cnt == 1]]
    print(f"  Extracted {len(surf_faces):,} surface triangle faces.")

    # 5. Build Mesh, Filter small components & Smooth
    print("[4/5] Optimizing mesh topology and applying surface smoothing...")
    raw_mesh = trimesh.Trimesh(vertices=down_pts, faces=surf_faces, vertex_colors=down_colors, process=True)

    # Keep significant connected components
    split_meshes = raw_mesh.split(only_watertight=False)
    if len(split_meshes) > 1:
        # Keep components with at least 50 faces
        kept_components = [m for m in split_meshes if len(m.faces) >= 50]
        if kept_components:
            mesh = trimesh.util.concatenate(kept_components)
        else:
            mesh = raw_mesh
    else:
        mesh = raw_mesh

    # Apply Taubin smoothing to smooth facets without volume shrinkage
    if smooth_iterations > 0 and len(mesh.faces) > 0:
        mesh = trimesh.smoothing.filter_taubin(mesh, iterations=smooth_iterations)

    # Compute vertex normals
    mesh.fix_normals()

    # 6. Export GLB
    print("[5/5] Exporting binary GLTF model (.glb)...")
    os.makedirs(os.path.dirname(out_glb_path), exist_ok=True)
    glb_data = mesh.export(file_type="glb")
    with open(out_glb_path, "wb") as f:
        f.write(glb_data)

    glb_size_mb = len(glb_data) / (1024 * 1024)
    print(f"  Exported: {out_glb_path}")
    print(f"  Vertices: {len(mesh.vertices):,}, Faces: {len(mesh.faces):,}")
    print(f"  File Size: {glb_size_mb:.2f} MiB (limit <= 20.0 MiB)")
    print(f"  Completed in {time.time() - t_start:.2f} seconds.")

    # Update manifest.json
    manifest_path = "scene/manifest.json"
    if os.path.exists(manifest_path):
        with open(manifest_path, "r") as f:
            manifest = json.load(f)
        
        # Add living_model.glb to visual artifacts if not present
        glb_entry = {
            "name": os.path.basename(out_glb_path),
            "type": "model/gltf-binary",
            "size_bytes": len(glb_data),
            "size_mb": round(glb_size_mb, 2),
            "vertices": len(mesh.vertices),
            "faces": len(mesh.faces)
        }
        
        # Replace or append
        existing = [v for v in manifest.get("visual", []) if v.get("name") != os.path.basename(out_glb_path)]
        existing.append(glb_entry)
        manifest["visual"] = existing
        
        with open(manifest_path, "w") as f:
            json.dump(manifest, f, indent=2)
        print(f"  Updated {manifest_path} with 3D model metadata.")

    return out_glb_path

if __name__ == "__main__":
    create_surface_mesh()
