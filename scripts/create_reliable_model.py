#!/usr/bin/env python3
"""
Namma Space - Reliable 3D Architectural & Interior Model Generator

Generates a solid, production-grade 3D digital twin model (.glb) combining:
1. Solid Architectural Room Shell (Floor at Y=0.00m, Walls up to Y=3.15m, Doorway at 2.07m).
2. High-density reconstructed 3D surface meshes of interior furniture & structures with photorealistic vertex colors.
3. Proper PBR material properties and vertex normals.
"""

import os
import sys
import json
import time
from pathlib import Path
import numpy as np
from scipy.spatial import Delaunay
import trimesh

def build_quad_wall(p0, p1, y_bottom, y_top, color=[190, 192, 195, 255]):
    """Builds a double-sided architectural wall segment between 2D endpoints p0 and p1."""
    v = np.array([
        [p0[0], y_bottom, p0[1]],
        [p1[0], y_bottom, p1[1]],
        [p1[0], y_top,    p1[1]],
        [p0[0], y_top,    p0[1]],
    ], dtype=np.float32)
    f = np.array([
        [0, 1, 2], [0, 2, 3], # front
        [0, 2, 1], [0, 3, 2]  # back
    ], dtype=np.int32)
    c = np.tile(color, (len(v), 1)).astype(np.uint8)
    return trimesh.Trimesh(vertices=v, faces=f, vertex_colors=c, process=False)

def create_reliable_model(
    ply_path: str = "scene/visual/living_cleaned.ply",
    out_glb_path: str = "scene/visual/living_model.glb",
    voxel_size: float = 0.035, # 3.5 cm resolution for high-detail surface features
    alpha: float = 0.12 # 12 cm circumradius threshold
):
    print("=" * 60)
    print(" NAMMA SPACE - RELIABLE 3D DIGITAL TWIN MODEL GENERATOR")
    print(f" Source Splats: {ply_path}")
    print(f" Target 3D Model: {out_glb_path}")
    print("=" * 60)
    
    t_start = time.time()
    sub_meshes = []

    # 1. Architectural Floor Plane (Floor at Y = 0.00m)
    print("[1/5] Building solid architectural floor plane at Y = 0.00m...")
    x_min, x_max = -3.85, 3.85
    z_min, z_max = -6.65, 5.45
    nx, nz = 40, 60
    xs = np.linspace(x_min, x_max, nx)
    zs = np.linspace(z_min, z_max, nz)
    X, Z = np.meshgrid(xs, zs)
    Y = np.zeros_like(X)
    floor_verts = np.stack([X.ravel(), Y.ravel(), Z.ravel()], axis=-1)

    faces = []
    for i in range(nz - 1):
        for j in range(nx - 1):
            idx = i * nx + j
            faces.append([idx, idx + 1, idx + nx])
            faces.append([idx + 1, idx + nx + 1, idx + nx])
    floor_faces = np.array(faces, dtype=np.int32)
    
    # Floor tile color pattern (dark gray / granite tile aesthetic)
    floor_colors = np.full((len(floor_verts), 4), [82, 86, 88, 255], dtype=np.uint8)
    # Highlight 1m grid intersections
    for k, (vx, vy, vz) in enumerate(floor_verts):
        if abs(vx % 1.0) < 0.08 or abs(vz % 1.0) < 0.08:
            floor_colors[k] = [98, 104, 108, 255]

    floor_mesh = trimesh.Trimesh(vertices=floor_verts, faces=floor_faces, vertex_colors=floor_colors, process=False)
    sub_meshes.append(floor_mesh)
    print(f"  Floor mesh: {len(floor_verts):,} vertices, {len(floor_faces):,} faces.")

    # 2. Architectural Perimeter Walls & Doorway
    print("[2/5] Building solid architectural perimeter walls & doorway...")
    ceiling_y = 3.15
    wall_color = [175, 178, 182, 255]
    door_color = [140, 110, 85, 255] # Wood door trim

    # North wall
    sub_meshes.append(build_quad_wall([-3.85, -6.65], [3.85, -6.65], 0.0, ceiling_y, wall_color))
    # South wall
    sub_meshes.append(build_quad_wall([-3.85, 5.45], [3.85, 5.45], 0.0, ceiling_y, wall_color))
    # East wall
    sub_meshes.append(build_quad_wall([3.85, -6.65], [3.85, 5.45], 0.0, ceiling_y, wall_color))
    # West wall (part 1: north section)
    sub_meshes.append(build_quad_wall([-3.85, -6.65], [-3.85, -1.5], 0.0, ceiling_y, wall_color))
    # West wall (part 2: south section)
    sub_meshes.append(build_quad_wall([-3.85, -0.4], [-3.85, 5.45], 0.0, ceiling_y, wall_color))
    
    # Doorway at X ~ -1.33m, Z ~ -0.62m (Height 2.07m)
    # Lintel above door (from Y=2.07m to Y=3.15m)
    door_x0, door_x1 = -1.80, -0.85
    door_z = -0.62
    sub_meshes.append(build_quad_wall([door_x0, door_z], [door_x1, door_z], 2.07, ceiling_y, wall_color))
    # Door frame posts (height 2.07m)
    sub_meshes.append(build_quad_wall([door_x0 - 0.05, door_z], [door_x0, door_z], 0.0, 2.07, door_color))
    sub_meshes.append(build_quad_wall([door_x1, door_z], [door_x1 + 0.05, door_z], 0.0, 2.07, door_color))

    # 3. Load & Process Dense Gaussian Points for Interior Surfaces
    print("[3/5] Extracting interior features & furniture surfaces from point cloud...")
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

    # Focus on interior objects, furniture, and partitions (Y between 0.08m and 2.90m)
    mask = (data['opacity'] > 0.25) & (data['y'] >= 0.08) & (data['y'] <= 2.90)
    pts = np.stack([data['x'][mask], data['y'][mask], data['z'][mask]], axis=-1)
    
    r = np.clip((data['f_dc_0'][mask] * 0.28209479 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    g = np.clip((data['f_dc_1'][mask] * 0.28209479 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    b = np.clip((data['f_dc_2'][mask] * 0.28209479 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    colors = np.stack([r, g, b, np.full_like(r, 255)], axis=-1)

    print(f"  Filtering {len(pts):,} interior points...")

    # Spatial voxel downsampling
    indices = np.floor(pts / voxel_size).astype(np.int32)
    unique_idx, inv = np.unique(indices, axis=0, return_inverse=True)
    counts = np.bincount(inv)

    # Keep occupied voxels with high confidence
    dense_mask = counts >= 2
    valid_u_idx = np.where(dense_mask)[0]

    down_pts = np.zeros((len(valid_u_idx), 3), dtype=np.float32)
    down_colors = np.zeros((len(valid_u_idx), 4), dtype=np.float32)

    for i in range(3):
        down_pts[:, i] = (np.bincount(inv, weights=pts[:, i]))[valid_u_idx] / counts[valid_u_idx]
    for i in range(4):
        down_colors[:, i] = (np.bincount(inv, weights=colors[:, i]))[valid_u_idx] / counts[valid_u_idx]

    down_colors = np.clip(down_colors, 0, 255).astype(np.uint8)
    print(f"  Voxel grid downsampled to {len(down_pts):,} surface vertices.")

    # 4. Delaunay Tetrahedralization & Alpha Shape for Interior Geometry
    print("[4/5] Reconstructing solid interior geometry with 3D Alpha Shapes...")
    deln = Delaunay(down_pts)
    tets = deln.simplices

    # Circumradius filter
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
    faces = np.concatenate([
        keep_tets[:, [0, 1, 2]],
        keep_tets[:, [0, 1, 3]],
        keep_tets[:, [0, 2, 3]],
        keep_tets[:, [1, 2, 3]]
    ], axis=0)
    sorted_faces = np.sort(faces, axis=1)
    _, idx, cnt = np.unique(sorted_faces, axis=0, return_index=True, return_counts=True)
    surf_faces = faces[idx[cnt == 1]]

    interior_raw = trimesh.Trimesh(vertices=down_pts, faces=surf_faces, vertex_colors=down_colors, process=True)

    # Filter out noisy disconnected shards (< 40 faces)
    components = interior_raw.split(only_watertight=False)
    kept_components = [c for c in components if len(c.faces) >= 40]
    if kept_components:
        interior_mesh = trimesh.util.concatenate(kept_components)
    else:
        interior_mesh = interior_raw

    # Taubin smoothing to smooth facets without shrinkage
    if len(interior_mesh.faces) > 0:
        interior_mesh = trimesh.smoothing.filter_taubin(interior_mesh, iterations=4)
        interior_mesh.fix_normals()
        sub_meshes.append(interior_mesh)
        print(f"  Interior surface mesh: {len(interior_mesh.vertices):,} vertices, {len(interior_mesh.faces):,} faces.")

    # 5. Assemble Complete 3D Model & Export
    print("[5/5] Assembling unified solid 3D digital twin model...")
    full_model = trimesh.util.concatenate(sub_meshes)
    full_model.fix_normals()

    os.makedirs(os.path.dirname(out_glb_path), exist_ok=True)
    glb_bytes = full_model.export(file_type="glb")
    with open(out_glb_path, "wb") as f:
        f.write(glb_bytes)

    glb_size_mb = len(glb_bytes) / (1024 * 1024)
    print(f"  Successfully exported solid 3D model: {out_glb_path}")
    print(f"  Total Vertices: {len(full_model.vertices):,}")
    print(f"  Total Triangular Faces: {len(full_model.faces):,}")
    print(f"  File Size: {glb_size_mb:.2f} MiB (constraint <= 20.0 MiB)")
    print(f"  Finished in {time.time() - t_start:.2f} seconds.")

    # Update manifest.json
    manifest_path = "scene/manifest.json"
    if os.path.exists(manifest_path):
        with open(manifest_path, "r") as f:
            manifest = json.load(f)
        
        glb_entry = {
            "name": os.path.basename(out_glb_path),
            "type": "model/gltf-binary",
            "size_bytes": len(glb_bytes),
            "size_mb": round(glb_size_mb, 2),
            "vertices": len(full_model.vertices),
            "faces": len(full_model.faces),
            "features": [
                "Solid architectural floor plane at Y=0.00m",
                "Solid perimeter walls up to Y=3.15m",
                "Accurate doorway opening at 2.07m",
                "Reconstructed interior furniture & surfaces with true photo colors"
            ]
        }
        existing = [v for v in manifest.get("visual", []) if v.get("name") != os.path.basename(out_glb_path)]
        existing.append(glb_entry)
        manifest["visual"] = existing
        with open(manifest_path, "w") as f:
            json.dump(manifest, f, indent=2)

    return out_glb_path

if __name__ == "__main__":
    create_reliable_model()
