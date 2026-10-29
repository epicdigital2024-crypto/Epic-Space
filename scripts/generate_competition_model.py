#!/usr/bin/env python3
"""
Epic Space - Photorealistic 3D Architectural Digital Twin Model Generator

Constructs a solid, phototextured, physically based 3D architectural digital twin (.glb)
using the 5.7K equirectangular imagery in `c:/Namma Space/images`:
- Polished Italian Breccia marble floor (datum Y = 0.00m) with PBR normal & roughness maps
- Seamless ivory Venetian plaster perimeter walls with micro-stipple PBR normal
- Baseboard skirting (0.10m tall) running continuously along room walls
- Ground-truth teak entrance doorway (strictly 2.07m height) with brass hardware
- Dropped ceiling at Y = 3.15m with warm golden LED cove lighting, dual CNC lattice strips, and dual 3D ceiling fans
- South wall: Pleated botanical embroidered taupe curtains with fold normal, curtain rod, split AC unit, corner bookshelf, and pendant light
- North-East wall: Mediterranean coastal terrace landscape mural framed in teak moulding
- East wall: Sony Bravia TV entertainment unit, white mounting panel, dark walnut backboard, backlit leaf jaali panel, hanging station clock, and floating media console with white drawers
- West wall: Chocolate velvet sectional L-sofa lounge with circular mandala embroidered headrests, striped throw cushions, and modern coffee table with geometric runner inlay
- Geometric teak room divider partition screen
- Breakfast nook counter with white rounded shelf, walnut corbels, Tuscan fresco window mural, and overhead spotlight canopy
- Kitchen doorway opening with interior perspective backdrop
- Budget: <= 20.0 MiB, 60 FPS WebGL performance
"""

import os
import sys
import json
import time
import math
from pathlib import Path
import numpy as np
from PIL import Image
import trimesh

def load_pbr_material(
    texture_path: str,
    normal_path: str = None,
    roughness: float = 0.50,
    metalness: float = 0.05,
    emissive_path: str = None,
    emissive_factor: list = None
):
    """Loads texture images and returns a Trimesh PBRMaterial with PBR maps."""
    base_img = None
    if texture_path and os.path.exists(texture_path):
        base_img = Image.open(texture_path)
    
    norm_img = None
    if normal_path and os.path.exists(normal_path):
        norm_img = Image.open(normal_path)
        
    emissive_img = None
    if emissive_path and os.path.exists(emissive_path):
        emissive_img = Image.open(emissive_path)
        
    return trimesh.visual.material.PBRMaterial(
        baseColorTexture=base_img,
        normalTexture=norm_img,
        roughnessFactor=roughness,
        metallicFactor=metalness,
        emissiveTexture=emissive_img,
        emissiveFactor=emissive_factor if emissive_factor else [0.0, 0.0, 0.0]
    )

def build_tilted_pillow(extents, position, tilt_deg, axis=[0, 0, 1], material=None, color=None):
    """Creates a 3D volumetric pillow/cushion tilted naturally against a backrest."""
    mesh = build_textured_box(extents, [0, 0, 0], material=material, color=color)
    rad = np.radians(tilt_deg)
    R = trimesh.transformations.rotation_matrix(rad, axis)
    mesh.apply_transform(R)
    mesh.apply_translation(position)
    return mesh

def build_textured_quad(
    p0, p1, y0, y1,
    uv_scale=(1.0, 1.0),
    material=None,
    double_sided=False,
    reverse_normal=False,
    flip_u=False
):
    """Creates a vertical rectangular textured quad wall/panel between (x,z) endpoints p0 and p1."""
    u_max, v_max = uv_scale
    v = np.array([
        [p0[0], y0, p0[1]],
        [p1[0], y0, p1[1]],
        [p1[0], y1, p1[1]],
        [p0[0], y1, p0[1]]
    ], dtype=np.float32)

    if flip_u:
        uv = np.array([[u_max, 0], [0, 0], [0, v_max], [u_max, v_max]], dtype=np.float32)
    else:
        uv = np.array([[0, 0], [u_max, 0], [u_max, v_max], [0, v_max]], dtype=np.float32)

    # Face winding: CCW when facing front of surface
    if reverse_normal:
        f = np.array([[0, 2, 1], [0, 3, 2]], dtype=np.int32)
    else:
        f = np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int32)

    if double_sided:
        f_back = f[:, [0, 2, 1]]
        faces = np.vstack([f, f_back + 4])
        v_double = np.vstack([v, v])
        uv_double = np.vstack([uv, uv])
        vis = trimesh.visual.TextureVisuals(uv=uv_double, material=material) if material else None
        mesh = trimesh.Trimesh(vertices=v_double, faces=faces, visual=vis, process=False)
    else:
        vis = trimesh.visual.TextureVisuals(uv=uv, material=material) if material else None
        mesh = trimesh.Trimesh(vertices=v, faces=f, visual=vis, process=False)

    return mesh

def build_circular_disk(radius, center, rot_y_deg=0.0, reverse_normal=False, sections=36, material=None):
    """Creates a planar circular disc mesh with polar UV mapping for round clock faces."""
    angles = np.linspace(0, 2 * np.pi, sections, endpoint=False)
    verts = [[0.0, 0.0, 0.0]]
    uvs = [[0.5, 0.5]]
    for a in angles:
        verts.append([radius * np.cos(a), radius * np.sin(a), 0.0])
        uvs.append([0.5 + 0.48 * np.cos(a), 0.5 + 0.48 * np.sin(a)])
    verts = np.array(verts, dtype=np.float64)
    uvs = np.array(uvs, dtype=np.float64)
    faces = []
    for i in range(1, sections):
        faces.append([0, i, i + 1])
    faces.append([0, sections, 1])
    faces = np.array(faces, dtype=np.int64)
    if not reverse_normal:
        faces = faces[:, [0, 2, 1]]  # CCW normal facing towards -Z
    mesh = trimesh.Trimesh(vertices=verts, faces=faces, process=False)
    if rot_y_deg != 0.0:
        mesh.apply_transform(trimesh.transformations.rotation_matrix(np.radians(rot_y_deg), [0, 1, 0]))
    mesh.apply_translation(center)
    mesh.visual = trimesh.visual.TextureVisuals(uv=uvs, material=material)
    return mesh

def build_pleated_curtain(z_range, y_range, x_base, amplitude=0.032, waves=6, num_z=48, num_y=16, material=None, double_sided=True):
    """Generates an authentic 3D undulating pleated fabric curtain mesh with sinusoidal fold depth."""
    z0, z1 = z_range
    y0, y1 = y_range
    z_vals = np.linspace(z0, z1, num_z)
    y_vals = np.linspace(y0, y1, num_y)
    verts = []
    uvs = []
    for iy, y in enumerate(y_vals):
        v = (y - y0) / (y1 - y0)
        for iz, z in enumerate(z_vals):
            u = (z - z0) / (z1 - z0)
            phase = 2.0 * np.pi * waves * u
            x = x_base + amplitude * np.sin(phase)
            verts.append([x, y, z])
            uvs.append([u, v])
    faces = []
    for iy in range(num_y - 1):
        for iz in range(num_z - 1):
            i0 = iy * num_z + iz
            i1 = i0 + 1
            i2 = (iy + 1) * num_z + iz
            i3 = i2 + 1
            faces.append([i0, i1, i3])
            faces.append([i0, i3, i2])
    verts = np.array(verts, dtype=np.float32)
    faces = np.array(faces, dtype=np.int32)
    uvs = np.array(uvs, dtype=np.float32)
    if double_sided:
        faces_rev = faces[:, [0, 2, 1]]
        faces_double = np.vstack([faces, faces_rev + len(verts)])
        verts_double = np.vstack([verts, verts])
        uvs_double = np.vstack([uvs, uvs])
        mesh = trimesh.Trimesh(vertices=verts_double, faces=faces_double, process=False)
        mesh.visual = trimesh.visual.TextureVisuals(uv=uvs_double, material=material)
    else:
        mesh = trimesh.Trimesh(vertices=verts, faces=faces, process=False)
        mesh.visual = trimesh.visual.TextureVisuals(uv=uvs, material=material)
    return mesh

def build_horizontal_quad(
    x_range, z_range, y,
    uv_scale=(1.0, 1.0),
    material=None,
    facing_down=False,
    double_sided=False
):
    """Creates a non-degenerate horizontal textured quad on the XZ plane at height y."""
    x0, x1 = min(x_range), max(x_range)
    z0, z1 = min(z_range), max(z_range)
    u_max, v_max = uv_scale

    if facing_down:
        v = np.array([
            [x0, y, z0],
            [x1, y, z0],
            [x1, y, z1],
            [x0, y, z1]
        ], dtype=np.float32)
        f = np.array([[0, 2, 1], [0, 3, 2]], dtype=np.int32)
    else:
        v = np.array([
            [x0, y, z1],
            [x1, y, z1],
            [x1, y, z0],
            [x0, y, z0]
        ], dtype=np.float32)
        f = np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int32)

    uv = np.array([[0, 0], [u_max, 0], [u_max, v_max], [0, v_max]], dtype=np.float32)

    if double_sided:
        f_back = f[:, [0, 2, 1]]
        faces = np.vstack([f, f_back + 4])
        v_double = np.vstack([v, v])
        uv_double = np.vstack([uv, uv])
        vis = trimesh.visual.TextureVisuals(uv=uv_double, material=material) if material else None
        mesh = trimesh.Trimesh(vertices=v_double, faces=faces, visual=vis, process=False)
    else:
        vis = trimesh.visual.TextureVisuals(uv=uv, material=material) if material else None
        mesh = trimesh.Trimesh(vertices=v, faces=f, visual=vis, process=False)

    return mesh

def build_textured_box(extents, position, material=None, color=None):
    """Creates a 6-sided box with 24 unwelded vertices for distortion-free PBR texture mapping."""
    dx, dy, dz = extents[0] / 2.0, extents[1] / 2.0, extents[2] / 2.0
    cx, cy, cz = position

    # 6 Faces with outward-facing CCW normals:
    # Top (+Y), Bottom (-Y), Front (+Z), Back (-Z), Right (+X), Left (-X)
    face_verts = [
        # Top (+Y): Normal [0, 1, 0]
        [[cx - dx, cy + dy, cz + dz], [cx + dx, cy + dy, cz + dz], [cx + dx, cy + dy, cz - dz], [cx - dx, cy + dy, cz - dz]],
        # Bottom (-Y): Normal [0, -1, 0]
        [[cx - dx, cy - dy, cz - dz], [cx + dx, cy - dy, cz - dz], [cx + dx, cy - dy, cz + dz], [cx - dx, cy - dy, cz + dz]],
        # Front (+Z): Normal [0, 0, 1]
        [[cx - dx, cy - dy, cz + dz], [cx + dx, cy - dy, cz + dz], [cx + dx, cy + dy, cz + dz], [cx - dx, cy + dy, cz + dz]],
        # Back (-Z): Normal [0, 0, -1]
        [[cx + dx, cy - dy, cz - dz], [cx - dx, cy - dy, cz - dz], [cx - dx, cy + dy, cz - dz], [cx + dx, cy + dy, cz - dz]],
        # Right (+X): Normal [1, 0, 0]
        [[cx + dx, cy - dy, cz + dz], [cx + dx, cy - dy, cz - dz], [cx + dx, cy + dy, cz - dz], [cx + dx, cy + dy, cz + dz]],
        # Left (-X): Normal [-1, 0, 0]
        [[cx - dx, cy - dy, cz - dz], [cx - dx, cy - dy, cz + dz], [cx - dx, cy + dy, cz + dz], [cx - dx, cy + dy, cz - dz]]
    ]

    verts = []
    faces = []
    uvs = []
    for i, f_pts in enumerate(face_verts):
        base_idx = i * 4
        verts.extend(f_pts)
        faces.append([base_idx, base_idx + 1, base_idx + 2])
        faces.append([base_idx, base_idx + 2, base_idx + 3])
        uvs.extend([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]])

    v_arr = np.array(verts, dtype=np.float32)
    f_arr = np.array(faces, dtype=np.int32)
    uv_arr = np.array(uvs, dtype=np.float32)

    if material is not None:
        vis = trimesh.visual.TextureVisuals(uv=uv_arr, material=material)
        return trimesh.Trimesh(vertices=v_arr, faces=f_arr, visual=vis, process=False)
    elif color is not None:
        rgba = [color[0]/255.0, color[1]/255.0, color[2]/255.0, (color[3] if len(color) > 3 else 255)/255.0]
        fallback_mat = trimesh.visual.material.PBRMaterial(baseColorFactor=rgba, roughnessFactor=0.45, metallicFactor=0.08)
        vis = trimesh.visual.TextureVisuals(uv=uv_arr, material=fallback_mat)
        return trimesh.Trimesh(vertices=v_arr, faces=f_arr, visual=vis, process=False)
    else:
        return trimesh.Trimesh(vertices=v_arr, faces=f_arr, process=False)

def build_colored_cylinder(radius, height, position, color=None, material=None, sections=24):
    """Creates a vertical cylinder along Y axis with cylindrical UV mapping and PBR material."""
    cyl = trimesh.creation.cylinder(radius=radius, height=height, sections=sections)
    cyl.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    cyl.apply_translation(position)
    v = cyl.vertices - position
    theta = np.arctan2(v[:, 2], v[:, 0])
    u = (theta / (2 * np.pi) + 0.5).astype(np.float32)
    v_coord = np.clip((v[:, 1] + height / 2.0) / max(height, 1e-4), 0.0, 1.0).astype(np.float32)
    uv = np.stack([u, v_coord], axis=-1)
    if material is not None:
        cyl.visual = trimesh.visual.TextureVisuals(uv=uv, material=material)
    elif color is not None:
        rgba = [color[0]/255.0, color[1]/255.0, color[2]/255.0, (color[3] if len(color) > 3 else 255)/255.0]
        mat = trimesh.visual.material.PBRMaterial(baseColorFactor=rgba, roughnessFactor=0.40, metallicFactor=0.15)
        cyl.visual = trimesh.visual.TextureVisuals(uv=uv, material=mat)
    return cyl

def generate_photorealistic_model(
    out_glb_path: str = "scene/visual/living_model.glb",
    manifest_path: str = "scene/manifest.json"
):
    print("=" * 68)
    print(" EPIC SPACE - HIGH-PRECISION PHOTOREALISTIC 3D MODEL BUILDER")
    print(f" Target Output: {out_glb_path}")
    print("=" * 68)
    t0 = time.time()

    tex_dir = Path("scene/textures")

    # Load All Photographic PBR Materials
    mat_floor = load_pbr_material(
        str(tex_dir / "floor_marble.jpg"),
        normal_path=str(tex_dir / "floor_marble_norm.jpg"),
        roughness=0.18,
        metalness=0.08
    )
    mat_plaster = load_pbr_material(
        str(tex_dir / "wall_plaster.jpg"),
        normal_path=str(tex_dir / "wall_plaster_norm.jpg"),
        roughness=0.68,
        metalness=0.02
    )
    mat_curtain = load_pbr_material(
        str(tex_dir / "curtains_taupe.jpg"),
        normal_path=str(tex_dir / "curtains_norm.jpg"),
        roughness=0.82,
        metalness=0.00
    )
    mat_mural = load_pbr_material(str(tex_dir / "mural_coastal.jpg"), roughness=0.55, metalness=0.02)
    mat_tv_screen = load_pbr_material(str(tex_dir / "tv_unit.jpg"), roughness=0.08, metalness=0.20)
    mat_tv_leaf = load_pbr_material(str(tex_dir / "tv_leaf_panel.jpg"), roughness=0.35, metalness=0.05, emissive_factor=[0.35, 0.30, 0.18])
    mat_walnut = load_pbr_material(str(tex_dir / "walnut_wood.jpg"), roughness=0.38, metalness=0.05) if (tex_dir / "walnut_wood.jpg").exists() else None
    mat_espresso = load_pbr_material(str(tex_dir / "espresso_fabric.jpg"), roughness=0.82, metalness=0.02) if (tex_dir / "espresso_fabric.jpg").exists() else None
    mat_speaker = load_pbr_material(str(tex_dir / "speaker_mesh.jpg"), roughness=0.90, metalness=0.02) if (tex_dir / "speaker_mesh.jpg").exists() else None
    mat_white_lacq = load_pbr_material(str(tex_dir / "white_lacquer.jpg"), roughness=0.32, metalness=0.02) if (tex_dir / "white_lacquer.jpg").exists() else None
    mat_sofa = load_pbr_material(str(tex_dir / "sofa_fabric.jpg"), roughness=0.80, metalness=0.02)
    mat_mandala = load_pbr_material(str(tex_dir / "sofa_mandala.jpg"), roughness=0.75, metalness=0.02)
    mat_sofa_striped = load_pbr_material(str(tex_dir / "sofa_striped.jpg"), roughness=0.75, metalness=0.02)
    mat_table = load_pbr_material(str(tex_dir / "coffee_table_top.jpg"), roughness=0.28, metalness=0.05)
    mat_door = load_pbr_material(
        str(tex_dir / "entrance_door.jpg"),
        normal_path=str(tex_dir / "entrance_door_norm.jpg") if (tex_dir / "entrance_door_norm.jpg").exists() else None,
        roughness=0.35,
        metalness=0.06
    )
    mat_corridor = load_pbr_material(
        str(tex_dir / "corridor_interior.jpg"),
        roughness=0.45,
        metalness=0.02
    ) if (tex_dir / "corridor_interior.jpg").exists() else mat_plaster
    mat_corr_door = load_pbr_material(
        str(tex_dir / "corridor_door_rectified.jpg"),
        normal_path=str(tex_dir / "corridor_door_norm.jpg") if (tex_dir / "corridor_door_norm.jpg").exists() else None,
        roughness=0.35,
        metalness=0.06
    ) if (tex_dir / "corridor_door_rectified.jpg").exists() else mat_door
    mat_cove_glow = trimesh.visual.material.PBRMaterial(
        baseColorFactor=[1.0, 0.96, 0.88, 1.0],
        emissiveFactor=[0.55, 0.45, 0.28],
        roughnessFactor=0.20,
        metallicFactor=0.05
    )
    mat_chrome = trimesh.visual.material.PBRMaterial(
        baseColorFactor=[0.88, 0.88, 0.90, 1.0],
        roughnessFactor=0.15,
        metallicFactor=0.92
    )
    mat_brass = trimesh.visual.material.PBRMaterial(
        baseColorFactor=[0.85, 0.72, 0.28, 1.0],
        roughnessFactor=0.22,
        metallicFactor=0.88
    )
    mat_fretwork = load_pbr_material(str(tex_dir / "fretwork_screen.jpg"), roughness=0.48, metalness=0.05)
    mat_station_clock = load_pbr_material(str(tex_dir / "station_clock_face.jpg"), roughness=0.25, metalness=0.08) if (tex_dir / "station_clock_face.jpg").exists() else mat_white_lacq
    mat_passage_curtain = load_pbr_material(str(tex_dir / "passage_curtain.jpg"), roughness=0.85, metalness=0.02) if (tex_dir / "passage_curtain.jpg").exists() else mat_curtain
    mat_plush = trimesh.visual.material.PBRMaterial(
        baseColorFactor=[0.93, 0.90, 0.84, 1.0],
        roughnessFactor=0.92,
        metallicFactor=0.01
    )
    mat_foyer_jaali = load_pbr_material(str(tex_dir / "foyer_jaali.jpg"), roughness=0.35, metalness=0.02, emissive_factor=[0.15, 0.15, 0.15]) if (tex_dir / "foyer_jaali.jpg").exists() else None
    mat_nook = load_pbr_material(str(tex_dir / "breakfast_nook.jpg"), roughness=0.50, metalness=0.05)
    mat_ceiling = load_pbr_material(str(tex_dir / "ceiling_cove.jpg"), roughness=0.60, metalness=0.00)
    mat_ceiling_cnc = load_pbr_material(str(tex_dir / "ceiling_cnc.jpg"), roughness=0.50, metalness=0.05)
    mat_portrait = load_pbr_material(str(tex_dir / "wall_portrait.jpg"), roughness=0.45, metalness=0.10)
    mat_ac = load_pbr_material(str(tex_dir / "wall_ac.jpg"), roughness=0.35, metalness=0.05)
    mat_kitchen = load_pbr_material(
        str(tex_dir / "kitchen_view.jpg"),
        normal_path=str(tex_dir / "kitchen_view_norm.jpg") if (tex_dir / "kitchen_view_norm.jpg").exists() else None,
        roughness=0.40,
        metalness=0.04
    )

    # Architectural Accent Colors
    dark_walnut = [58, 38, 25, 255]
    brass_gold  = [212, 175, 55, 255]
    white_lacq  = [245, 245, 248, 255]
    charcoal    = [28, 28, 30, 255]
    spot_glow   = [255, 245, 220, 255]

    scene = trimesh.Scene()

    # Room Metric Dimensions (Authentic living room dimensions from SfM reconstruction)
    x_min, x_max = -1.85, 1.85   # 3.70m wide
    z_min, z_max = -2.25, 2.55   # 4.80m long
    ceiling_y = 2.60             # 2.60m true ceiling height

    # -------------------------------------------------------------
    # 1. Floor Plane (datum Y = 0.00m) with Clean Breccia Marble
    # -------------------------------------------------------------
    print("[1/12] Generating polished Italian Breccia marble floor plane (datum Y = 0.00m)...")
    nx, nz = 24, 32
    xs = np.linspace(x_min, x_max, nx)
    zs = np.linspace(z_min, z_max, nz)
    X, Z = np.meshgrid(xs, zs)
    Y = np.full_like(X, 0.00)

    floor_verts = np.stack([X.ravel(), Y.ravel(), Z.ravel()], axis=-1)
    floor_faces = []
    for i in range(nz - 1):
        for j in range(nx - 1):
            idx = i * nx + j
            floor_faces.append([idx, idx + nx, idx + 1])
            floor_faces.append([idx + 1, idx + nx, idx + nx + 1])
    floor_faces = np.array(floor_faces, dtype=np.int32)

    # 1.20m physical tile repeat mapping
    u_repeat = (x_max - x_min) / 1.20
    v_repeat = (z_max - z_min) / 1.20
    u_coords = (X.ravel() - x_min) / (x_max - x_min) * u_repeat
    v_coords = (Z.ravel() - z_min) / (z_max - z_min) * v_repeat
    floor_uvs = np.stack([u_coords, v_coords], axis=-1).astype(np.float32)

    floor_faces_double = np.vstack([floor_faces, floor_faces[:, [0, 2, 1]] + len(floor_verts)])
    floor_verts_double = np.vstack([floor_verts, floor_verts])
    floor_uvs_double = np.vstack([floor_uvs, floor_uvs])
    floor_mesh = trimesh.Trimesh(
        vertices=floor_verts_double,
        faces=floor_faces_double,
        visual=trimesh.visual.TextureVisuals(uv=floor_uvs_double, material=mat_floor),
        process=False
    )
    scene.add_geometry(floor_mesh, node_name="floor_marble")

    # Baseboard Skirting (0.08m height) routed cleanly around doorway and hallway passage
    print("  Adding architectural marble baseboard skirting (0.08m height)...")
    skirt_h = 0.08
    skirt_t = 0.015
    # South skirting (window perimeter)
    scene.add_geometry(build_textured_box([x_max - x_min, skirt_h, skirt_t], [(x_min + x_max)/2, skirt_h/2, z_min + skirt_t/2], material=mat_walnut), node_name="skirt_south")
    # North skirting:
    # 1. West of kitchen opening (X in [x_min, -1.45m])
    scene.add_geometry(build_textured_box([-1.45 - x_min, skirt_h, skirt_t], [(x_min + -1.45)/2, skirt_h/2, z_max - skirt_t/2], material=mat_walnut), node_name="skirt_north_west")
    # 2. Mid wall between kitchen opening and breakfast nook (X in [-0.45, -0.15m])
    scene.add_geometry(build_textured_box([-0.15 - (-0.45), skirt_h, skirt_t], [(-0.45 + -0.15)/2, skirt_h/2, z_max - skirt_t/2], material=mat_walnut), node_name="skirt_north_mid")
    # 3. Breakfast nook & coastal mural wall (X in [-0.15, x_max])
    scene.add_geometry(build_textured_box([x_max - (-0.15), skirt_h, skirt_t], [(-0.15 + x_max)/2, skirt_h/2, z_max - skirt_t/2], material=mat_walnut), node_name="skirt_north_east")
    # East skirting split around hallway passage (Z in [0.95, 1.85m])
    scene.add_geometry(build_textured_box([skirt_t, skirt_h, 0.95 - z_min], [x_max - skirt_t/2, skirt_h/2, (z_min + 0.95)/2], material=mat_walnut), node_name="skirt_east_south")
    scene.add_geometry(build_textured_box([skirt_t, skirt_h, z_max - 1.85], [x_max - skirt_t/2, skirt_h/2, (1.85 + z_max)/2], material=mat_walnut), node_name="skirt_east_north")
    # West skirting split around entrance door architrave (Z in [1.04, 2.11m])
    scene.add_geometry(build_textured_box([skirt_t, skirt_h, 1.04 - z_min], [x_min + skirt_t/2, skirt_h/2, (z_min + 1.04)/2], material=mat_walnut), node_name="skirt_west_south")
    scene.add_geometry(build_textured_box([skirt_t, skirt_h, z_max - 2.11], [x_min + skirt_t/2, skirt_h/2, (2.11 + z_max)/2], material=mat_walnut), node_name="skirt_west_north")

    # -------------------------------------------------------------
    # 2. Architectural Gypsum False Ceiling (Y = 2.60m) with Perimeter Cove Glow & Recessed Downlights
    # -------------------------------------------------------------
    print("[2/12] Constructing architectural false ceiling with perimeter cove lighting...")
    
    # 1. Base Pristine White Plaster Ceiling Slab at Y = 2.60m (full double-sided mesh)
    ceil_verts = np.stack([X.ravel(), np.full_like(X.ravel(), ceiling_y), Z.ravel()], axis=-1)
    ceil_faces = floor_faces[:, [0, 2, 1]] # Downward facing normals
    ceil_u = (X.ravel() - x_min) / (x_max - x_min) * 2.0
    ceil_v = (Z.ravel() - z_min) / (z_max - z_min) * 2.0
    ceil_uvs = np.stack([ceil_u, ceil_v], axis=-1).astype(np.float32)

    ceil_faces_double = np.vstack([ceil_faces, ceil_faces[:, [0, 2, 1]] + len(ceil_verts)])
    ceil_verts_double = np.vstack([ceil_verts, ceil_verts])
    ceil_uvs_double = np.vstack([ceil_uvs, ceil_uvs])
    ceil_mesh = trimesh.Trimesh(
        vertices=ceil_verts_double,
        faces=ceil_faces_double,
        visual=trimesh.visual.TextureVisuals(uv=ceil_uvs_double, material=mat_plaster),
        process=False
    )
    scene.add_geometry(ceil_mesh, node_name="ceiling_plaster_base")

    # 2. Architectural Dropped False-Ceiling Perimeter Soffit (Drop: 0.07m from Y=2.53m to 2.60m, Width: 0.35m)
    # Solid, crisp architectural gypsum soffit boxes along all 4 room perimeters:
    soffit_w = 0.35
    soffit_drop = 0.07
    soffit_y = ceiling_y - soffit_drop / 2.0  # 2.565m
    
    # South Soffit (along balcony curtain wall)
    scene.add_geometry(
        build_textured_box([x_max - x_min, soffit_drop, soffit_w], [(x_min + x_max)/2.0, soffit_y, z_min + soffit_w / 2.0], material=mat_white_lacq),
        node_name="ceiling_soffit_south"
    )
    # North Soffit (along dining / mural wall)
    scene.add_geometry(
        build_textured_box([x_max - x_min, soffit_drop, soffit_w], [(x_min + x_max)/2.0, soffit_y, z_max - soffit_w / 2.0], material=mat_white_lacq),
        node_name="ceiling_soffit_north"
    )
    # West Soffit (along sofa / entrance wall)
    scene.add_geometry(
        build_textured_box([soffit_w, soffit_drop, (z_max - soffit_w) - (z_min + soffit_w)], [x_min + soffit_w / 2.0, soffit_y, (z_min + z_max)/2.0], material=mat_white_lacq),
        node_name="ceiling_soffit_west"
    )
    # East Soffit (along TV / hallway wall)
    scene.add_geometry(
        build_textured_box([soffit_w, soffit_drop, (z_max - soffit_w) - (z_min + soffit_w)], [x_max - soffit_w / 2.0, soffit_y, (z_min + z_max)/2.0], material=mat_white_lacq),
        node_name="ceiling_soffit_east"
    )

    # 3. Hidden Warm Ambient Cove Light Strip (recessed inside tray lip, soft warm architectural glow)
    cove_glow_lip = 0.025
    cove_y = ceiling_y - soffit_drop + cove_glow_lip / 2.0
    tray_x0, tray_x1 = x_min + soffit_w, x_max - soffit_w
    tray_z0, tray_z1 = z_min + soffit_w, z_max - soffit_w
    scene.add_geometry(build_textured_box([tray_x1 - tray_x0, cove_glow_lip, 0.015], [(tray_x0 + tray_x1)/2.0, cove_y, tray_z0 + 0.008], material=mat_cove_glow), node_name="cove_light_south")
    scene.add_geometry(build_textured_box([tray_x1 - tray_x0, cove_glow_lip, 0.015], [(tray_x0 + tray_x1)/2.0, cove_y, tray_z1 - 0.008], material=mat_cove_glow), node_name="cove_light_north")
    scene.add_geometry(build_textured_box([0.015, cove_glow_lip, tray_z1 - tray_z0], [tray_x0 + 0.008, cove_y, (tray_z0 + tray_z1)/2.0], material=mat_cove_glow), node_name="cove_light_west")
    scene.add_geometry(build_textured_box([0.015, cove_glow_lip, tray_z1 - tray_z0], [tray_x1 - 0.008, cove_y, (tray_z0 + tray_z1)/2.0], material=mat_cove_glow), node_name="cove_light_east")

    # 4. Symmetrical Flush Architectural LED Downlights recessed into dropped soffits (Y = 2.53m)
    spot_y = ceiling_y - soffit_drop
    for sz in [-1.30, 0.15, 1.60]:
        # West row
        scene.add_geometry(build_colored_cylinder(0.045, 0.008, [x_min + soffit_w / 2.0, spot_y - 0.004, sz], material=mat_white_lacq), node_name=f"soffit_downlight_w_{sz}")
        scene.add_geometry(build_colored_cylinder(0.028, 0.009, [x_min + soffit_w / 2.0, spot_y - 0.004, sz], material=mat_cove_glow), node_name=f"soffit_bulb_w_{sz}")
        # East row
        scene.add_geometry(build_colored_cylinder(0.045, 0.008, [x_max - soffit_w / 2.0, spot_y - 0.004, sz], material=mat_white_lacq), node_name=f"soffit_downlight_e_{sz}")
        scene.add_geometry(build_colored_cylinder(0.028, 0.009, [x_max - soffit_w / 2.0, spot_y - 0.004, sz], material=mat_cove_glow), node_name=f"soffit_bulb_e_{sz}")

    # 5. Mathematically Precise 3-Blade Modern Brushed Nickel Ceiling Fan
    print("  Mounting centered 3-blade brushed nickel ceiling fan...")
    fan_cx, fan_cz = 0.00, -0.40  # Symmetrically centered over living room seating area
    fan_hub_y = 2.45
    # Motor hub & mounting downrod
    scene.add_geometry(build_colored_cylinder(0.09, 0.08, [fan_cx, fan_hub_y, fan_cz], material=mat_speaker), node_name="fan_motor_hub")
    scene.add_geometry(build_colored_cylinder(0.014, 0.12, [fan_cx, ceiling_y - 0.06, fan_cz], material=mat_chrome), node_name="fan_downrod")
    scene.add_geometry(build_colored_cylinder(0.05, 0.025, [fan_cx, ceiling_y - 0.012, fan_cz], material=mat_white_lacq), node_name="fan_canopy")

    # 3 Aerodynamic walnut blades with exact 120-degree radial symmetry around hub
    blade_len = 0.52
    blade_w = 0.11
    blade_t = 0.010
    blade_hub_offset = 0.085  # Hub radius
    for angle in [0, 120, 240]:
        rad = math.radians(angle)
        # Create blade box at local origin
        blade_geom = build_textured_box([blade_w, blade_t, blade_len], [0.0, 0.0, 0.0], material=mat_walnut)
        # Offset along local Z so inner tip attaches to hub
        blade_geom.apply_translation([0.0, 0.0, blade_hub_offset + blade_len / 2.0])
        # Rotate around local Y axis by angle
        blade_geom.apply_transform(trimesh.transformations.rotation_matrix(rad, [0, 1, 0]))
        # Translate to fan hub position in world space
        blade_geom.apply_translation([fan_cx, fan_hub_y - 0.01, fan_cz])
        scene.add_geometry(blade_geom, node_name=f"fan_blade_{angle}")

    # -------------------------------------------------------------
    # 3. South Wall (Z = -2.25m): Pleated Botanical Curtains, AC Unit & Bookshelf
    # -------------------------------------------------------------
    print("[3/12] Building South curtain wall with pleated folds, AC unit & bookshelf...")
    curtain_mesh = build_textured_quad(
        p0=[x_min, z_min], p1=[x_max, z_min],
        y0=0.00, y1=ceiling_y,
        uv_scale=(3.0, 1.0),
        material=mat_curtain,
        double_sided=True
    )
    scene.add_geometry(curtain_mesh, node_name="south_curtains")

    # Dark Walnut Curtain Rod
    rod = trimesh.creation.cylinder(radius=0.018, height=x_max - x_min, sections=16)
    rod.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))
    rod.apply_translation([(x_min + x_max)/2, 2.45, z_min + 0.05])
    uv_rod = np.tile([0.5, 0.5], (len(rod.vertices), 1))
    rod.visual = trimesh.visual.TextureVisuals(uv=uv_rod, material=mat_walnut)
    scene.add_geometry(rod, node_name="curtain_rod")

    # Split AC Unit (unwelded box mapping)
    ac_box = build_textured_box([0.80, 0.24, 0.18], [0.00, 2.22, z_min + 0.10], material=mat_ac)
    scene.add_geometry(ac_box, node_name="ac_unit")

    # Tower Speaker in South-East corner immediately adjacent to TV unit
    speaker_tw_x = x_max - 0.16
    speaker_tw_z = -1.62
    speaker_tw_w = 0.30
    speaker_tw_d = 0.30
    speaker_tw_h = 1.70
    speaker_tower_body = build_textured_box([speaker_tw_w, speaker_tw_h, speaker_tw_d], [speaker_tw_x, speaker_tw_h / 2.0, speaker_tw_z], material=mat_walnut)
    scene.add_geometry(speaker_tower_body, node_name="tower_speaker_cabinet")
    # Acoustic dark charcoal speaker grille on front face (facing West into the room)
    speaker_tower_grille = build_textured_box([0.015, speaker_tw_h - 0.08, speaker_tw_d - 0.04], [speaker_tw_x - speaker_tw_w/2.0 - 0.008, speaker_tw_h / 2.0, speaker_tw_z], material=mat_speaker)
    scene.add_geometry(speaker_tower_grille, node_name="tower_speaker_grille")

    # Modern Hanging Cage Pendant Lamp in South-West corner
    pend_x, pend_z = -1.50, z_min + 0.35
    scene.add_geometry(build_colored_cylinder(0.004, 0.50, [pend_x, ceiling_y - 0.25, pend_z], material=mat_speaker), node_name="pendant_cord")
    scene.add_geometry(build_textured_box([0.18, 0.28, 0.18], [pend_x, ceiling_y - 0.65, pend_z], material=mat_speaker), node_name="pendant_cage")
    scene.add_geometry(build_colored_cylinder(0.035, 0.09, [pend_x, ceiling_y - 0.65, pend_z], material=mat_white_lacq), node_name="pendant_bulb")

    # -------------------------------------------------------------
    # 4. East Wall (X = 1.85m): Plaster Walls & Hallway Passage Corridor
    # -------------------------------------------------------------
    print("[4/12] Assembling East wall, hallway passage corridor & Sony TV console...")
    pass_z0, pass_z1 = 0.95, 1.85
    pass_h = 2.07

    # East Wall Segment 1: South of hallway passage (Z: z_min to 0.95m)
    # reverse_normal=False gives normal [-1, 0, 0] facing directly into the room
    east_wall_s = build_textured_quad(
        p0=[x_max, z_min], p1=[x_max, pass_z0],
        y0=0.00, y1=ceiling_y,
        uv_scale=(2.5, 1.0),
        material=mat_plaster,
        reverse_normal=False,
        double_sided=True
    )
    scene.add_geometry(east_wall_s, node_name="east_wall_south")

    # East Wall Segment 2: Lintel above hallway passage (Z: 0.95m to 1.85m, Y: 2.07m to 2.60m)
    east_wall_lintel = build_textured_quad(
        p0=[x_max, pass_z0], p1=[x_max, pass_z1],
        y0=pass_h, y1=ceiling_y,
        uv_scale=(1.0, 1.0),
        material=mat_plaster,
        reverse_normal=False,
        double_sided=True
    )
    scene.add_geometry(east_wall_lintel, node_name="east_passage_lintel")

    # East Wall Segment 3: North of hallway passage (Z: 1.85m to z_max)
    east_wall_n = build_textured_quad(
        p0=[x_max, pass_z1], p1=[x_max, z_max],
        y0=0.00, y1=ceiling_y,
        uv_scale=(1.0, 1.0),
        material=mat_plaster,
        reverse_normal=False,
        double_sided=True
    )
    scene.add_geometry(east_wall_n, node_name="east_wall_north")

    # 3D Hallway Passage Corridor Assembly (Extending East: X from 1.85m to 3.20m)
    corr_x_end = 3.20
    # Hallway Corridor Floor (polished marble matching living room)
    corr_floor = build_horizontal_quad(
        x_range=[x_max, corr_x_end],
        z_range=[pass_z0, pass_z1],
        y=0.00,
        uv_scale=((corr_x_end - x_max) / 1.20, (pass_z1 - pass_z0) / 1.20),
        material=mat_floor,
        double_sided=True
    )
    scene.add_geometry(corr_floor, node_name="corridor_floor")

    # Hallway Corridor Ceiling (plaster matching living room ceiling)
    corr_ceil = build_horizontal_quad(
        x_range=[x_max, corr_x_end],
        z_range=[pass_z0, pass_z1],
        y=ceiling_y,
        material=mat_plaster,
        facing_down=True,
        double_sided=True
    )
    scene.add_geometry(corr_ceil, node_name="corridor_ceiling")

    # Hallway Corridor South Wall (at Z = pass_z0, normal points North [0, 0, 1] into corridor)
    corr_wall_s = build_textured_quad(
        p0=[x_max, pass_z0], p1=[corr_x_end, pass_z0],
        y0=0.00, y1=ceiling_y,
        uv_scale=((corr_x_end - x_max) / 1.20, 1.0),
        material=mat_plaster,
        reverse_normal=False,
        double_sided=True
    )
    scene.add_geometry(corr_wall_s, node_name="corridor_wall_south")

    # Hallway Corridor North Wall (at Z = pass_z1, normal points South [0, 0, -1] into corridor)
    corr_wall_n = build_textured_quad(
        p0=[corr_x_end, pass_z1], p1=[x_max, pass_z1],
        y0=0.00, y1=ceiling_y,
        uv_scale=((corr_x_end - x_max) / 1.20, 1.0),
        material=mat_plaster,
        reverse_normal=False,
        double_sided=True
    )
    scene.add_geometry(corr_wall_n, node_name="corridor_wall_north")

    # -------------------------------------------------------------
    # Hallway Corridor End Wall & Orthorectified Architectural 3D Door Assembly
    # -------------------------------------------------------------
    # Corridor spans Z in [pass_z0, pass_z1] = [0.95, 1.85m] (width 0.90m)
    # Centered Doorway opening: Z in [1.02, 1.78m] (width 0.76m, height 2.07m)
    c_door_z0, c_door_z1 = 1.02, 1.78
    c_door_w = c_door_z1 - c_door_z0  # 0.76m
    c_door_h = 2.07
    c_door_cz = (c_door_z0 + c_door_z1) / 2.0  # 1.40m

    # 1. Corridor End Wall - Left Plaster Section (Z in [0.95, 1.02m], Y in [0, 2.60m])
    corr_end_wall_l = build_textured_quad(
        p0=[corr_x_end, pass_z0], p1=[corr_x_end, c_door_z0],
        y0=0.00, y1=ceiling_y,
        material=mat_plaster,
        reverse_normal=False,
        double_sided=True
    )
    scene.add_geometry(corr_end_wall_l, node_name="corridor_end_wall_left")

    # 2. Corridor End Wall - Right Plaster Section (Z in [1.78, 1.85m], Y in [0, 2.60m])
    corr_end_wall_r = build_textured_quad(
        p0=[corr_x_end, c_door_z1], p1=[corr_x_end, pass_z1],
        y0=0.00, y1=ceiling_y,
        material=mat_plaster,
        reverse_normal=False,
        double_sided=True
    )
    scene.add_geometry(corr_end_wall_r, node_name="corridor_end_wall_right")

    # 3. Corridor End Wall - Lintel Section (Z in [1.02, 1.78m], Y in [2.07, 2.60m])
    corr_end_lintel = build_textured_quad(
        p0=[corr_x_end, c_door_z0], p1=[corr_x_end, c_door_z1],
        y0=c_door_h, y1=ceiling_y,
        material=mat_plaster,
        reverse_normal=False,
        double_sided=True
    )
    scene.add_geometry(corr_end_lintel, node_name="corridor_end_lintel")

    # 4. 3D Architectural Walnut Door Jamb Casing (Left, Right, Top)
    c_jamb_t = 0.045
    scene.add_geometry(build_textured_box([0.06, c_door_h, c_jamb_t], [corr_x_end - 0.015, c_door_h / 2.0, c_door_z0 + c_jamb_t / 2.0], material=mat_walnut), node_name="corridor_door_jamb_l")
    scene.add_geometry(build_textured_box([0.06, c_door_h, c_jamb_t], [corr_x_end - 0.015, c_door_h / 2.0, c_door_z1 - c_jamb_t / 2.0], material=mat_walnut), node_name="corridor_door_jamb_r")
    scene.add_geometry(build_textured_box([0.06, c_jamb_t, c_door_w], [corr_x_end - 0.015, c_door_h + c_jamb_t / 2.0, c_door_cz], material=mat_walnut), node_name="corridor_door_jamb_top")

    # 5. Room-Facing Architectural Architrave Casing Mouldings (projecting 1.5cm into corridor)
    c_casing_x = corr_x_end - 0.012
    scene.add_geometry(build_textured_box([0.025, c_door_h + 0.04, 0.05], [c_casing_x, (c_door_h + 0.04) / 2.0, c_door_z0 - 0.025], material=mat_walnut), node_name="corridor_door_arch_l")
    scene.add_geometry(build_textured_box([0.025, c_door_h + 0.04, 0.05], [c_casing_x, (c_door_h + 0.04) / 2.0, c_door_z1 + 0.025], material=mat_walnut), node_name="corridor_door_arch_r")
    scene.add_geometry(build_textured_box([0.025, 0.05, c_door_w + 0.10], [c_casing_x, c_door_h + 0.025, c_door_cz], material=mat_walnut), node_name="corridor_door_arch_top")

    # 6. Recessed 3D Solid Door Leaf (Recessed 2.5cm back into jamb, perfectly vertical & centered)
    c_door_recess_x = corr_x_end + 0.025
    c_leaf_w = c_door_w - 0.04  # 0.72m
    c_leaf_h = c_door_h - 0.02  # 2.05m
    c_leaf_t = 0.035
    scene.add_geometry(
        build_textured_box([c_leaf_t, c_leaf_h, c_leaf_w], [c_door_recess_x, c_leaf_h / 2.0 + 0.01, c_door_cz], material=mat_walnut),
        node_name="corridor_door_core"
    )

    # 7. Perfectly Orthorectified Door Face Quad (zero tilt, zero slant, perfectly vertical)
    c_face_x = c_door_recess_x - c_leaf_t / 2.0 - 0.001
    corr_door_face = build_textured_quad(
        p0=[c_face_x, c_door_cz - c_leaf_w / 2.0],
        p1=[c_face_x, c_door_cz + c_leaf_w / 2.0],
        y0=0.01, y1=c_leaf_h + 0.01,
        uv_scale=(1.0, 1.0),
        material=mat_corr_door,
        reverse_normal=False,
        double_sided=True
    )
    scene.add_geometry(corr_door_face, node_name="corridor_door_face")

    # 8. Polished Brass Lever Handle and Lock Plate on corridor door
    scene.add_geometry(build_textured_box([0.035, 0.12, 0.035], [c_face_x - 0.018, 0.98, c_door_cz + c_leaf_w / 2.0 - 0.08], material=mat_brass), node_name="corridor_door_escutcheon")
    scene.add_geometry(build_colored_cylinder(0.009, 0.10, [c_face_x - 0.035, 0.98, c_door_cz + c_leaf_w / 2.0 - 0.08], material=mat_brass), node_name="corridor_door_lever")

    # 9. Door threshold sill on floor
    scene.add_geometry(build_textured_box([0.06, 0.012, c_door_w], [corr_x_end - 0.01, 0.006, c_door_cz], material=mat_walnut), node_name="corridor_door_threshold")

    # 10. End Wall baseboard skirting
    scene.add_geometry(build_textured_box([skirt_t, skirt_h, c_door_z0 - pass_z0], [corr_x_end - skirt_t/2.0, skirt_h/2.0, (pass_z0 + c_door_z0)/2.0], material=mat_walnut), node_name="corridor_end_skirt_l")
    scene.add_geometry(build_textured_box([skirt_t, skirt_h, pass_z1 - c_door_z1], [corr_x_end - skirt_t/2.0, skirt_h/2.0, (c_door_z1 + pass_z1)/2.0], material=mat_walnut), node_name="corridor_end_skirt_r")

    # Hallway Architectural Walnut Architrave Casing around opening at X = x_max
    scene.add_geometry(build_textured_box([0.05, pass_h, 0.05], [x_max - 0.015, pass_h / 2.0, pass_z0 + 0.025], material=mat_walnut), node_name="corridor_casing_l")
    scene.add_geometry(build_textured_box([0.05, pass_h, 0.05], [x_max - 0.015, pass_h / 2.0, pass_z1 - 0.025], material=mat_walnut), node_name="corridor_casing_r")
    scene.add_geometry(build_textured_box([0.05, 0.05, pass_z1 - pass_z0], [x_max - 0.015, pass_h + 0.025, (pass_z0 + pass_z1) / 2.0], material=mat_walnut), node_name="corridor_casing_top")

    # Recessed warm spotlight inside corridor
    scene.add_geometry(
        build_colored_cylinder(0.045, 0.012, [(x_max + corr_x_end) / 2.0, ceiling_y - 0.01, (pass_z0 + pass_z1) / 2.0], material=mat_white_lacq),
        node_name="corridor_ceiling_spotlight"
    )

    # Corridor baseboard skirting along South and North corridor walls
    scene.add_geometry(build_textured_box([corr_x_end - x_max, skirt_h, skirt_t], [(x_max + corr_x_end)/2.0, skirt_h/2.0, pass_z0 + skirt_t/2.0], material=mat_walnut), node_name="corridor_skirt_s")
    scene.add_geometry(build_textured_box([corr_x_end - x_max, skirt_h, skirt_t], [(x_max + corr_x_end)/2.0, skirt_h/2.0, pass_z1 - skirt_t/2.0], material=mat_walnut), node_name="corridor_skirt_n")

    # TV Entertainment Center: from z = -1.45 to 0.45 (centered at z = -0.50)
    tv_z0, tv_z1 = -1.45, 0.45
    tv_cx = x_max - 0.06 # 1.79m
    tv_cz = (tv_z0 + tv_z1) / 2 # -0.50m

    # Dark Walnut Backboard Panel
    tv_backboard = build_textured_box([0.03, 1.85, 1.90], [tv_cx, 1.25, tv_cz], material=mat_walnut)
    scene.add_geometry(tv_backboard, node_name="tv_walnut_backboard")

    # Horizontal Walnut Display Shelves on left side of TV backboard (trophy / framed photo display)
    scene.add_geometry(build_textured_box([0.14, 0.025, 0.18], [tv_cx - 0.07, 1.05, -1.35], material=mat_walnut), node_name="tv_shelf_lower")
    scene.add_geometry(build_textured_box([0.14, 0.025, 0.18], [tv_cx - 0.07, 1.55, -1.35], material=mat_walnut), node_name="tv_shelf_upper")

    # Authentic Warm Ivory TV Mount Panel (depth separated: front at tv_cx - 0.040, centered at Z = -0.65)
    # Extends from Z = -1.26 to Z = -0.04 (clean 1.22m width, no overlap with jaali panel)
    tv_white_mount = build_textured_box([0.024, 1.12, 1.22], [tv_cx - 0.028, 1.28, -0.65], material=mat_white_lacq)
    scene.add_geometry(tv_white_mount, node_name="tv_white_mounting_board")

    # Slim Dark TV Chassis / Bezel
    tv_bezel = build_textured_box([0.014, 0.67, 1.04], [tv_cx - 0.047, 1.275, -0.65], material=mat_speaker)
    scene.add_geometry(tv_bezel, node_name="tv_screen_bezel")

    # Sony Bravia 50-inch Flat Screen TV (glossy OLED panel with standby mark)
    # p0 is North (viewer's left when looking at East wall), p1 is South (viewer's right)
    # This guarantees SONY logo reads naturally left-to-right!
    tv_display = build_textured_quad(
        p0=[tv_cx - 0.056, -0.15], p1=[tv_cx - 0.056, -1.15],
        y0=0.95, y1=1.60,
        uv_scale=(1.0, 1.0),
        material=mat_tv_screen,
        reverse_normal=True,
        flip_u=True
    )
    scene.add_geometry(tv_display, node_name="tv_screen_display")

    # Backlit Botanical Leaf Jaali Panel (depth separated, clean side-by-side placement from Z = 0.02 to 0.35)
    leaf_panel = build_textured_quad(
        p0=[tv_cx - 0.020, 0.35], p1=[tv_cx - 0.020, 0.02],
        y0=0.45, y1=2.05,
        uv_scale=(1.0, 1.0),
        material=mat_tv_leaf,
        reverse_normal=True
    )
    scene.add_geometry(leaf_panel, node_name="tv_backlit_leaf_jaali")

    # Upper Walnut Display Shelf
    scene.add_geometry(build_textured_box([0.16, 0.03, 1.85], [tv_cx - 0.08, 2.18, tv_cz], material=mat_walnut), node_name="tv_upper_shelf")

    # Audio Components on console: Subwoofer with walnut body & acoustic mesh grille
    sub_body = build_textured_box([0.22, 0.30, 0.22], [tv_cx - 0.14, 0.66, 0.20], material=mat_walnut)
    scene.add_geometry(sub_body, node_name="tv_subwoofer_body")
    sub_grille = build_textured_box([0.015, 0.26, 0.18], [tv_cx - 0.258, 0.66, 0.20], material=mat_speaker)
    scene.add_geometry(sub_grille, node_name="tv_subwoofer_grille")

    # Center set-top audio box on console
    scene.add_geometry(build_textured_box([0.20, 0.06, 0.36], [tv_cx - 0.20, 0.54, -0.65], material=mat_speaker), node_name="tv_center_speaker")

    # Wall-mounted surround speaker above TV
    scene.add_geometry(build_textured_box([0.10, 0.22, 0.14], [tv_cx - 0.04, 2.02, -0.65], material=mat_speaker), node_name="tv_surround_speaker")

    # Lower Floating Media Console Cabinet with rich dark walnut wood
    tv_base = build_textured_box([0.36, 0.38, 1.90], [tv_cx - 0.18, 0.32, tv_cz], material=mat_walnut)
    scene.add_geometry(tv_base, node_name="tv_cabinet_base")
    # Authentic white bottom reveal shelf underneath walnut console (from 360 photo)
    tv_reveal = build_textured_box([0.34, 0.03, 1.84], [tv_cx - 0.17, 0.115, tv_cz], material=mat_white_lacq)
    scene.add_geometry(tv_reveal, node_name="tv_console_white_reveal")

    # 3 Separate Drawer Fronts with subtle reveal gaps and sleek pull handles
    drawer_ranges = [(-1.40, -0.82), (-0.79, -0.21), (-0.18, 0.40)]
    for d_idx, (dz0, dz1) in enumerate(drawer_ranges):
        d_cz = (dz0 + dz1) / 2.0
        d_len = dz1 - dz0
        drawer_box = build_textured_box([0.02, 0.32, d_len], [tv_cx - 0.37, 0.32, d_cz], material=mat_walnut)
        scene.add_geometry(drawer_box, node_name=f"tv_drawer_{d_idx+1}")
        handle = build_textured_box([0.012, 0.015, 0.18], [tv_cx - 0.384, 0.32, d_cz], material=mat_speaker)
        scene.add_geometry(handle, node_name=f"tv_drawer_handle_{d_idx+1}")

    # -------------------------------------------------------------
    # Hallway Passage Pleated Curtain & Dark Rod Assembly (from User Photo)
    # -------------------------------------------------------------
    rod_y = 2.22
    rod_x = x_max - 0.02  # 1.83m
    rod_z0, rod_z1 = pass_z0 - 0.05, pass_z1 + 0.05  # 0.90m to 1.90m
    curtain_rod = trimesh.creation.cylinder(radius=0.014, height=rod_z1 - rod_z0, sections=16)
    curtain_rod.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    curtain_rod.apply_translation([rod_x, rod_y, (rod_z0 + rod_z1) / 2.0])
    curtain_rod.visual.material = mat_speaker
    scene.add_geometry(curtain_rod, node_name="passage_curtain_rod")

    # Dark Metal Ball Finials at Rod Ends
    finial_l = trimesh.creation.icosphere(subdivisions=2, radius=0.024)
    finial_l.apply_translation([rod_x, rod_y, rod_z0 - 0.01])
    finial_l.visual.material = mat_speaker
    scene.add_geometry(finial_l, node_name="passage_curtain_finial_l")
    finial_r = trimesh.creation.icosphere(subdivisions=2, radius=0.024)
    finial_r.apply_translation([rod_x, rod_y, rod_z1 + 0.01])
    finial_r.visual.material = mat_speaker
    scene.add_geometry(finial_r, node_name="passage_curtain_finial_r")

    # Dark Eyelet Grommet Rings along Rod
    num_rings = 12
    ring_zs = np.linspace(pass_z0 + 0.04, pass_z1 - 0.04, num_rings)
    ring_geoms = []
    for rz in ring_zs:
        rg = trimesh.creation.cylinder(radius=0.022, height=0.008, sections=12)
        rg.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
        rg.apply_translation([rod_x, rod_y, rz])
        ring_geoms.append(rg)
    rings_combined = trimesh.util.concatenate(ring_geoms)
    rings_combined.visual.material = mat_speaker
    scene.add_geometry(rings_combined, node_name="passage_curtain_grommets")

    # 3D Undulating Pleated Taupe Fabric Curtain
    passage_curtain_mesh = build_pleated_curtain(
        z_range=[pass_z0, pass_z1],
        y_range=[0.02, rod_y - 0.02],
        x_base=rod_x,
        amplitude=0.032,
        waves=6,
        num_z=48,
        num_y=16,
        material=mat_passage_curtain,
        double_sided=True
    )
    scene.add_geometry(passage_curtain_mesh, node_name="passage_pleated_curtain")

    # -------------------------------------------------------------
    # Vintage Victorian Railway Station Wall Clock on Scroll Bracket
    # -------------------------------------------------------------
    # Mounted to the left of the hallway passage casing on East wall at Z = 0.82m, Y = 1.95m
    clock_cx = x_max - 0.17  # 1.68m
    clock_cy = 1.92
    clock_cz = pass_z0 - 0.13  # 0.82m
    clock_yaw_deg = 15.0  # Angled 15 deg towards room center

    # 1. Wall Mounting Base Plate (flush to East wall)
    scene.add_geometry(
        build_textured_box([0.02, 0.28, 0.05], [x_max - 0.01, clock_cy + 0.04, clock_cz], material=mat_speaker),
        node_name="station_clock_baseplate"
    )
    # 2. Horizontal Iron Arm extending out from wall to clock
    scene.add_geometry(
        build_textured_box([abs(x_max - clock_cx), 0.018, 0.018], [(x_max + clock_cx) / 2.0, clock_cy + 0.14, clock_cz], material=mat_speaker),
        node_name="station_clock_arm"
    )
    # 3. Diagonal Scroll Strut connecting wall to horizontal arm
    scroll_strut = trimesh.creation.cylinder(radius=0.008, height=0.22, sections=8)
    scroll_strut.apply_transform(trimesh.transformations.rotation_matrix(np.radians(45.0), [0, 0, 1]))
    scroll_strut.apply_translation([(x_max + clock_cx) / 2.0 + 0.03, clock_cy + 0.05, clock_cz])
    scroll_strut.visual.material = mat_speaker
    scene.add_geometry(scroll_strut, node_name="station_clock_scroll_strut")

    # 4. Double-Sided Cylindrical Station Clock Body
    clock_body = trimesh.creation.cylinder(radius=0.108, height=0.038, sections=36)
    clock_body.apply_transform(trimesh.transformations.rotation_matrix(np.radians(clock_yaw_deg), [0, 1, 0]))
    clock_body.apply_translation([clock_cx, clock_cy, clock_cz])
    clock_body.visual.material = mat_speaker
    scene.add_geometry(clock_body, node_name="station_clock_body")

    # 5. Top Crest / Hanging Loop
    crest = trimesh.creation.cylinder(radius=0.018, height=0.015, sections=12)
    crest.apply_translation([clock_cx, clock_cy + 0.115, clock_cz])
    crest.visual.material = mat_speaker
    scene.add_geometry(crest, node_name="station_clock_crest")

    # 6. Front Clock Face (South, facing living room with photorealistic dial)
    clock_face_s = build_circular_disk(
        radius=0.102,
        center=[
            clock_cx - 0.020 * np.sin(np.radians(clock_yaw_deg)),
            clock_cy,
            clock_cz - 0.020 * np.cos(np.radians(clock_yaw_deg))
        ],
        rot_y_deg=clock_yaw_deg,
        reverse_normal=False,
        sections=36,
        material=mat_station_clock
    )
    scene.add_geometry(clock_face_s, node_name="station_clock_face_south")

    # 7. Rear Clock Face (North, facing hallway passage with photorealistic dial)
    clock_face_n = build_circular_disk(
        radius=0.102,
        center=[
            clock_cx + 0.020 * np.sin(np.radians(clock_yaw_deg)),
            clock_cy,
            clock_cz + 0.020 * np.cos(np.radians(clock_yaw_deg))
        ],
        rot_y_deg=clock_yaw_deg + 180.0,
        reverse_normal=False,
        sections=36,
        material=mat_station_clock
    )
    scene.add_geometry(clock_face_n, node_name="station_clock_face_north")

    # -------------------------------------------------------------
    # 5. West Wall (X = -1.85m): Sectional L-Sofa, Foyer Partition & Entrance Door
    # -------------------------------------------------------------
    print("[5/12] Building West wall, sectional L-sofa, entrance door & foyer partition...")
    # Main Entrance Doorway metric coordinates on West wall
    door_z0, door_z1 = 1.10, 2.05
    door_w = door_z1 - door_z0  # 0.95m
    door_h = 2.07               # Ground truth metric scale anchor strictly 2.07m

    # Plaster Wall Sections on West Wall (reverse_normal=True + double_sided=True ensures normal [+1, 0, 0] into room)
    west_wall_south = build_textured_quad(
        p0=[x_min, z_min], p1=[x_min, door_z0],
        y0=0.00, y1=ceiling_y,
        uv_scale=(2.5, 1.0),
        material=mat_plaster,
        reverse_normal=True,
        double_sided=True
    )
    scene.add_geometry(west_wall_south, node_name="west_wall_south")

    door_lintel = build_textured_quad(
        p0=[x_min, door_z0], p1=[x_min, door_z1],
        y0=door_h, y1=ceiling_y,
        uv_scale=(1.0, 1.0),
        material=mat_plaster,
        reverse_normal=True,
        double_sided=True
    )
    scene.add_geometry(door_lintel, node_name="door_lintel")

    west_wall_north = build_textured_quad(
        p0=[x_min, door_z1], p1=[x_min, z_max],
        y0=0.00, y1=ceiling_y,
        uv_scale=(1.0, 1.0),
        material=mat_plaster,
        reverse_normal=True,
        double_sided=True
    )
    scene.add_geometry(west_wall_north, node_name="west_wall_north")

    # High-Fidelity Recessed Architectural Door Leaf (recessed 3.5cm into wall opening)
    door_recess_x = x_min - 0.035  # -1.885m
    door_cz = (door_z0 + door_z1) / 2.0  # 1.575m
    door_leaf_w = door_w - 0.04    # 0.91m
    door_leaf_h = door_h - 0.02    # 2.05m
    door_leaf_t = 0.038            # 3.8cm solid core teak

    # 3D Door Leaf Box (solid core door)
    door_leaf_box = build_textured_box(
        [door_leaf_t, door_leaf_h, door_leaf_w],
        [door_recess_x, door_leaf_h / 2.0 + 0.01, door_cz],
        material=mat_walnut
    )
    scene.add_geometry(door_leaf_box, node_name="entrance_door_core")

    # Ground-Truth Photographic Teak Front Face with PBR Normals & Roughness
    door_face_x = door_recess_x + door_leaf_t / 2.0 + 0.002  # -1.864m
    door_front_face = build_textured_quad(
        p0=[door_face_x, door_cz + door_leaf_w / 2.0],
        p1=[door_face_x, door_cz - door_leaf_w / 2.0],
        y0=0.01, y1=door_leaf_h + 0.01,
        uv_scale=(1.0, 1.0),
        material=mat_door,
        reverse_normal=False,
        double_sided=True
    )
    scene.add_geometry(door_front_face, node_name="entrance_door_face")

    # 3D Architectural Door Jamb / Rough Opening Lining (Left, Right, Header)
    jamb_depth = 0.10
    jamb_x = x_min - 0.02
    scene.add_geometry(build_textured_box([jamb_depth, door_h, 0.045], [jamb_x, door_h / 2.0, door_z0 + 0.022], material=mat_walnut), node_name="door_jamb_l")
    scene.add_geometry(build_textured_box([jamb_depth, door_h, 0.045], [jamb_x, door_h / 2.0, door_z1 - 0.022], material=mat_walnut), node_name="door_jamb_r")
    scene.add_geometry(build_textured_box([jamb_depth, 0.045, door_w], [jamb_x, door_h + 0.022, door_cz], material=mat_walnut), node_name="door_jamb_top")

    # Room-Side Architectural Architrave Casing Mouldings (projecting 1.5cm into room at X = x_min + 0.015m)
    casing_x = x_min + 0.015
    scene.add_geometry(build_textured_box([0.03, door_h + 0.05, 0.06], [casing_x, (door_h + 0.05) / 2.0, door_z0 - 0.03], material=mat_walnut), node_name="door_architrave_l")
    scene.add_geometry(build_textured_box([0.03, door_h + 0.05, 0.06], [casing_x, (door_h + 0.05) / 2.0, door_z1 + 0.03], material=mat_walnut), node_name="door_architrave_r")
    scene.add_geometry(build_textured_box([0.03, 0.06, door_w + 0.18], [casing_x, door_h + 0.03, door_cz], material=mat_walnut), node_name="door_architrave_top")

    # Polished Brass Architectural Door Hardware:
    handle_z = door_z1 - 0.12  # 1.93m
    handle_x = door_face_x + 0.035
    # Standoff brackets
    scene.add_geometry(build_textured_box([0.04, 0.025, 0.025], [door_face_x + 0.02, 1.25, handle_z], material=mat_brass), node_name="door_handle_bracket_top")
    scene.add_geometry(build_textured_box([0.04, 0.025, 0.025], [door_face_x + 0.02, 0.85, handle_z], material=mat_brass), node_name="door_handle_bracket_bot")
    # Vertical cylindrical bar pull handle
    scene.add_geometry(build_colored_cylinder(0.013, 0.50, [handle_x, 1.05, handle_z], material=mat_brass), node_name="door_handle_pull_bar")
    # Brass lock / deadbolt cylinder & escutcheon
    scene.add_geometry(build_textured_box([0.015, 0.09, 0.04], [door_face_x + 0.008, 0.98, handle_z + 0.04], material=mat_brass), node_name="door_lock_escutcheon")
    # Brass optical door viewer / peephole at eye level (1.55m)
    scene.add_geometry(build_colored_cylinder(0.012, 0.045, [door_recess_x + 0.02, 1.55, door_cz], material=mat_brass), node_name="door_peephole")
    # Door threshold sill on floor
    scene.add_geometry(build_textured_box([0.08, 0.014, door_w], [x_min - 0.01, 0.007, door_cz], material=mat_walnut), node_name="door_threshold")

    # Dark Coir "WELCOME" Entrance Doormat on floor in front of doorway
    doormat = build_textured_box([0.50, 0.012, 0.80], [x_min + 0.32, 0.006, door_cz], material=mat_espresso)
    scene.add_geometry(doormat, node_name="entrance_doormat")

    # Grey Wall Switchboard Panel adjacent to doorway
    scene.add_geometry(build_textured_box([0.02, 0.18, 0.12], [x_min + 0.01, 1.20, door_z0 - 0.20], material=mat_white_lacq), node_name="switchboard_panel")

    # Foyer Partition Screen with Dual White Laser-Cut Floral Jaali Panels
    foyer_z = 0.70
    foyer_x0, foyer_x1 = x_min, -1.05
    # Low dark walnut shoe bench / console base
    foyer_bench = build_textured_box([abs(foyer_x1 - foyer_x0), 0.42, 0.28], [(foyer_x0 + foyer_x1) / 2, 0.21, foyer_z], material=mat_walnut)
    scene.add_geometry(foyer_bench, node_name="foyer_shoe_bench")

    # Vertical framing posts
    scene.add_geometry(build_textured_box([0.05, ceiling_y, 0.05], [foyer_x1, ceiling_y / 2, foyer_z], material=mat_walnut), node_name="foyer_post_outer")
    scene.add_geometry(build_textured_box([0.04, ceiling_y, 0.05], [foyer_x0 + 0.02, ceiling_y / 2, foyer_z], material=mat_walnut), node_name="foyer_post_inner")
    scene.add_geometry(build_textured_box([abs(foyer_x1 - foyer_x0), 0.04, 0.04], [(foyer_x0 + foyer_x1) / 2, 1.30, foyer_z], material=mat_walnut), node_name="foyer_rail_mid")
    scene.add_geometry(build_textured_box([abs(foyer_x1 - foyer_x0), 0.04, 0.04], [(foyer_x0 + foyer_x1) / 2, 2.45, foyer_z], material=mat_walnut), node_name="foyer_rail_top")

    # Dual White Laser-Cut Floral Jaali Screens
    foyer_jaali_mat = mat_foyer_jaali if mat_foyer_jaali else mat_tv_leaf
    foyer_jaali_lower = build_textured_quad(
        p0=[foyer_x0 + 0.05, foyer_z], p1=[foyer_x1 - 0.05, foyer_z],
        y0=0.45, y1=1.28,
        uv_scale=(1.0, 1.0),
        material=foyer_jaali_mat,
        double_sided=True
    )
    scene.add_geometry(foyer_jaali_lower, node_name="foyer_jaali_lower")

    foyer_jaali_upper = build_textured_quad(
        p0=[foyer_x0 + 0.05, foyer_z], p1=[foyer_x1 - 0.05, foyer_z],
        y0=1.32, y1=2.40,
        uv_scale=(1.0, 1.0),
        material=foyer_jaali_mat,
        double_sided=True
    )
    scene.add_geometry(foyer_jaali_upper, node_name="foyer_jaali_upper")

    # Framed Portrait Artwork on West Wall
    art_z = -0.40
    art_mesh = build_textured_quad(
        p0=[x_min + 0.02, art_z - 0.25], p1=[x_min + 0.02, art_z + 0.25],
        y0=1.55, y1=2.05,
        uv_scale=(1.0, 1.0),
        material=mat_portrait
    )
    scene.add_geometry(art_mesh, node_name="wall_portrait_art")
    scene.add_geometry(build_colored_cylinder(0.012, 0.30, [x_min + 0.06, 2.10, art_z], material=mat_walnut), node_name="picture_light_tube")

    # -------------------------------------------------------------
    # High-Fidelity Ground-Truth Sectional L-Sofa Assembly (from User Photo)
    # -------------------------------------------------------------
    # 4 distinct backrest panels along West wall (Z in [-1.65, 0.45m]),
    # 4 circular lace-embroidered mandala medallions,
    # 4 horizontal rectangular striped lumbar pillows in a neat row,
    # Chaise return section projecting forward on South side (Z in [-1.65, -0.90m]),
    # South side armrest rail along chaise (Z in [-1.65, -1.55m]),
    # North armrest console beside foyer screen (Z in [0.45, 0.58m]),
    # Coffee table centered in L-nook in front of main seating.
    
    # 1. Base Plinths (Y in [0.00, 0.08m])
    # Chaise Plinth (South side, extending forward to X = -0.30m)
    scene.add_geometry(
        build_textured_box([1.44, 0.08, 0.70], [-1.05, 0.04, -1.275], material=mat_espresso),
        node_name="sofa_chaise_plinth"
    )
    # Main Seating Plinth (Middle & North)
    scene.add_geometry(
        build_textured_box([0.82, 0.08, 1.30], [-1.36, 0.04, -0.225], material=mat_espresso),
        node_name="sofa_base_plinth"
    )

    # 2. Seat Platform Decks (Y in [0.08, 0.35m])
    # Chaise Return Deck (South side)
    scene.add_geometry(
        build_textured_box([1.50, 0.27, 0.75], [-1.05, 0.215, -1.275], material=mat_espresso),
        node_name="sofa_chaise_deck"
    )
    # Main 3-Seater Deck (Middle & North)
    scene.add_geometry(
        build_textured_box([0.88, 0.27, 1.35], [-1.36, 0.215, -0.225], material=mat_espresso),
        node_name="sofa_main_deck"
    )

    # 3. Armrests
    # North Armrest Console (Left side beside foyer screen, Z in [0.45, 0.58m])
    scene.add_geometry(
        build_textured_box([0.88, 0.46, 0.13], [-1.36, 0.31, 0.515], material=mat_espresso),
        node_name="sofa_north_armrest"
    )
    scene.add_geometry(
        build_textured_box([0.90, 0.025, 0.14], [-1.36, 0.552, 0.515], material=mat_walnut),
        node_name="sofa_armrest_tray"
    )
    # South Side Armrest Rail along Chaise (Right side next to curtains, Z in [-1.65, -1.55m])
    scene.add_geometry(
        build_textured_box([1.35, 0.46, 0.10], [-1.05, 0.31, -1.60], material=mat_espresso),
        node_name="sofa_south_armrest"
    )
    scene.add_geometry(
        build_textured_box([1.37, 0.02, 0.11], [-1.05, 0.55, -1.60], material=mat_walnut),
        node_name="sofa_south_armrest_trim"
    )

    # 4. Plush 3D Volumetric Seat Cushions (Y in [0.35, 0.46m], thickness 11cm)
    # Chaise Long Mattress Cushion (South side, projecting forward to X = -0.32m)
    scene.add_geometry(
        build_textured_box([1.30, 0.11, 0.64], [-0.97, 0.405, -1.23], material=mat_sofa),
        node_name="sofa_cushion_chaise"
    )
    # Main 3 Seating Cushions
    scene.add_geometry(
        build_textured_box([0.70, 0.11, 0.44], [-1.27, 0.405, 0.225], material=mat_sofa),
        node_name="sofa_cushion_1"
    )
    scene.add_geometry(
        build_textured_box([0.70, 0.11, 0.44], [-1.27, 0.405, -0.225], material=mat_sofa),
        node_name="sofa_cushion_2"
    )
    scene.add_geometry(
        build_textured_box([0.70, 0.11, 0.44], [-1.27, 0.405, -0.675], material=mat_sofa),
        node_name="sofa_cushion_3"
    )

    # 5. Continuous 3D Cushioned Backrest (Volumetric! 18cm thick, Y in [0.35, 0.88m])
    # 4 Symmetrical Backrest Panels along West wall
    sofa_bays = [0.1875, -0.3375, -0.8625, -1.3875]
    for idx_b, b_z in enumerate(sofa_bays):
        scene.add_geometry(
            build_textured_box([0.18, 0.53, 0.51], [-1.73, 0.615, b_z], material=mat_espresso),
            node_name=f"sofa_backrest_panel_{idx_b+1}"
        )

    # Continuous Ergonomic Headrest Roll Capping Backrest (Y in [0.85, 0.92m])
    scene.add_geometry(
        build_textured_box([0.18, 0.07, 2.15], [-1.73, 0.885, -0.60], material=mat_espresso),
        node_name="sofa_headrest_roll"
    )

    # 6. Exactly 4 Integrated Mandala Embroidered Medallions (1 on each backrest bay)
    for idx_m, mz in enumerate(sofa_bays):
        m_quad = build_textured_quad(
            p0=[-1.637, mz - 0.16], p1=[-1.637, mz + 0.16],
            y0=0.55, y1=0.87,
            uv_scale=(1.0, 1.0),
            material=mat_mandala,
            reverse_normal=False,
            double_sided=True
        )
        scene.add_geometry(m_quad, node_name=f"sofa_mandala_{idx_m+1}")

    # 7. Exactly 4 Horizontal Rectangular Striped Lumbar Pillows (1 in front of each backrest bay)
    # Resting upright side-by-side in a neat row, tilted ~8 deg against backrest
    for idx_p, pz in enumerate(sofa_bays):
        pillow_mesh = build_tilted_pillow([0.12, 0.25, 0.46], [-1.54, 0.485, pz], tilt_deg=8.0, material=mat_sofa_striped)
        scene.add_geometry(pillow_mesh, node_name=f"sofa_lumbar_pillow_{idx_p+1}")

    # 8. Chaise Front Accent Dark Walnut Trim Plinth (South side)
    scene.add_geometry(
        build_textured_box([0.025, 0.06, 0.75], [-0.29, 0.03, -1.275], material=mat_walnut),
        node_name="sofa_chaise_trim_front"
    )

    # 9. Realistic Room Accessories from User Photo
    # Matte Black Laptop on Chaise
    scene.add_geometry(
        build_textured_box([0.24, 0.015, 0.35], [-0.75, 0.465, -1.25], material=mat_espresso, color=[0.12, 0.12, 0.13, 1.0]),
        node_name="chaise_laptop_matte_black"
    )

    # Modern Low-Profile Coffee Table (centered in front of main 3-seater section)
    table_x, table_z = -0.55, -0.225
    table_w, table_l, table_h = 0.55, 0.95, 0.38

    # Solid Dark Walnut Wood Frame
    table_frame = build_textured_box([table_w, 0.04, table_l], [table_x, table_h - 0.02, table_z], material=mat_walnut)
    scene.add_geometry(table_frame, node_name="coffee_table_frame")

    # Ceramic runner inlay (+4mm depth separation above frame to eliminate coplanar flickering)
    table_top_quad = build_horizontal_quad(
        x_range=[table_x - table_w/2 + 0.04, table_x + table_w/2 - 0.04],
        z_range=[table_z - table_l/2 + 0.04, table_z + table_l/2 - 0.04],
        y=table_h + 0.004,
        uv_scale=(1.0, 2.0),
        material=mat_table
    )
    scene.add_geometry(table_top_quad, node_name="coffee_table_top_inlay")

    # Dark Walnut Square Sturdy Table Legs
    for dx in [-table_w/2 + 0.04, table_w/2 - 0.04]:
        for dz in [-table_l/2 + 0.04, table_l/2 - 0.04]:
            scene.add_geometry(
                build_textured_box([0.038, table_h - 0.04, 0.038], [table_x + dx, (table_h - 0.04)/2, table_z + dz], material=mat_walnut),
                node_name=f"table_leg_{dx}_{dz}"
            )

    # Accessories on Coffee Table (from User Photo)
    # Dark Blue Laptop on Coffee Table
    scene.add_geometry(
        build_textured_box([0.23, 0.014, 0.33], [table_x, table_h + 0.012, table_z - 0.05], material=mat_walnut, color=[0.08, 0.14, 0.25, 1.0]),
        node_name="coffee_table_laptop_tuf"
    )
    # White Wireless Mouse
    scene.add_geometry(
        build_textured_box([0.055, 0.018, 0.09], [table_x + 0.12, table_h + 0.012, table_z + 0.18], material=mat_white_lacq, color=[0.92, 0.92, 0.94, 1.0]),
        node_name="coffee_table_wireless_mouse"
    )
    # Black Smartphone
    scene.add_geometry(
        build_textured_box([0.075, 0.008, 0.15], [table_x - 0.10, table_h + 0.008, table_z + 0.22], material=mat_tv_screen, color=[0.05, 0.05, 0.06, 1.0]),
        node_name="coffee_table_smartphone"
    )

    # -------------------------------------------------------------
    # 6. Room Divider Partition: Geometric Teak Fretwork 3D Lattice in XY Plane
    # -------------------------------------------------------------
    print("[6/12] Constructing geometric teak fretwork room divider screen (3D lattice)...")
    screen_z = z_max - 0.10  # 2.45m
    screen_x0, screen_x1 = 0.85, x_max  # 0.85m to 1.85m (width 1.00m)
    fretwork_geoms = []

    def add_fretwork_bar_xy(x_range, y_range, z_c=screen_z, thickness_z=0.045, color=dark_walnut, material=mat_walnut):
        dx = max(0.008, abs(x_range[1] - x_range[0]))
        dy = max(0.008, abs(y_range[1] - y_range[0]))
        cx = (x_range[0] + x_range[1]) / 2.0
        cy = (y_range[0] + y_range[1]) / 2.0
        fretwork_geoms.append(build_textured_box([dx, dy, thickness_z], [cx, cy, z_c], color=color, material=material))

    def add_fretwork_rect_xy(x0, x1, y0, y1, bar_t=0.032, z_c=screen_z, color=dark_walnut, material=mat_walnut):
        add_fretwork_bar_xy([x0, x1], [y0, y0 + bar_t], z_c, color=color, material=material)
        add_fretwork_bar_xy([x0, x1], [y1 - bar_t, y1], z_c, color=color, material=material)
        add_fretwork_bar_xy([x0, x0 + bar_t], [y0 + bar_t, y1 - bar_t], z_c, color=color, material=material)
        add_fretwork_bar_xy([x1 - bar_t, x1], [y0 + bar_t, y1 - bar_t], z_c, color=color, material=material)

    # 1. Outer Vertical Stiles (floor to ceiling)
    # Outer right stile (anchoring plush monkey)
    add_fretwork_bar_xy([screen_x0, screen_x0 + 0.045], [0.00, ceiling_y], screen_z)
    # Inner left stile (flush against East wall corner)
    add_fretwork_bar_xy([screen_x1 - 0.045, screen_x1], [0.00, ceiling_y], screen_z)

    # 2. Outer Top Header and Floor Sill
    add_fretwork_bar_xy([screen_x0, screen_x1], [0.00, 0.06], screen_z)
    add_fretwork_bar_xy([screen_x0, screen_x1], [ceiling_y - 0.05, ceiling_y], screen_z)

    # 3. Interlocking Geometric Mondrian Rectangles (matching User Photo exactly)
    # Lower Section: outer frame & nested inner square
    add_fretwork_rect_xy(screen_x0 + 0.08, screen_x0 + 0.68, 0.12, 0.88, bar_t=0.032)
    add_fretwork_rect_xy(screen_x0 + 0.20, screen_x0 + 0.56, 0.24, 0.76, bar_t=0.028)
    add_fretwork_bar_xy([screen_x0 + 0.74, screen_x0 + 0.775], [0.06, 0.88], screen_z)

    # Mid Section: interlocking vertical rectangle & inner frame
    add_fretwork_rect_xy(screen_x0 + 0.32, screen_x0 + 0.86, 0.72, 1.58, bar_t=0.032)
    add_fretwork_rect_xy(screen_x0 + 0.44, screen_x0 + 0.74, 0.86, 1.44, bar_t=0.028)

    # Upper Section: interlocking horizontal frame & inner frame
    add_fretwork_rect_xy(screen_x0 + 0.08, screen_x0 + 0.62, 1.42, 2.22, bar_t=0.032)
    add_fretwork_rect_xy(screen_x0 + 0.20, screen_x0 + 0.50, 1.55, 2.09, bar_t=0.028)

    # Top Accent Section: high frame & nested inner square
    add_fretwork_rect_xy(screen_x0 + 0.46, screen_x0 + 0.86, 1.82, 2.48, bar_t=0.032)
    add_fretwork_rect_xy(screen_x0 + 0.56, screen_x0 + 0.76, 1.94, 2.36, bar_t=0.028)

    # 4. Structural Connecting Struts
    add_fretwork_bar_xy([screen_x0 + 0.045, screen_x0 + 0.08], [1.42, 1.455], screen_z)
    add_fretwork_bar_xy([screen_x0 + 0.86, screen_x1 - 0.045], [1.55, 1.585], screen_z)
    add_fretwork_bar_xy([screen_x0 + 0.045, screen_x0 + 0.08], [0.50, 0.535], screen_z)
    add_fretwork_bar_xy([screen_x0 + 0.68, screen_x0 + 0.86], [0.85, 0.885], screen_z)
    add_fretwork_bar_xy([screen_x0 + 0.32, screen_x0 + 0.355], [0.06, 0.12], screen_z)

    fretwork_combined = trimesh.util.concatenate(fretwork_geoms)
    scene.add_geometry(fretwork_combined, node_name="room_divider_fretwork")

    # -------------------------------------------------------------
    # Cute White Plush Monkey Toy clinging to outer front stile of screen
    # -------------------------------------------------------------
    monkey_parts = []
    m_cx = screen_x0 + 0.0225  # 0.8725m
    m_cy = 2.05
    m_cz = screen_z - 0.045  # Projecting in front of screen towards living room
    # Head at upper height (Y ~ 2.18m)
    m_head = trimesh.creation.icosphere(subdivisions=2, radius=0.055)
    m_head.apply_translation([m_cx, 2.18, m_cz])
    monkey_parts.append(m_head)
    # Snout
    m_snout = trimesh.creation.icosphere(subdivisions=2, radius=0.028)
    m_snout.apply_translation([m_cx, 2.16, m_cz - 0.04])
    monkey_parts.append(m_snout)
    # Left and Right Ears
    for de in [-0.045, 0.045]:
        m_ear = trimesh.creation.icosphere(subdivisions=1, radius=0.022)
        m_ear.apply_translation([m_cx + de, 2.21, m_cz])
        monkey_parts.append(m_ear)
    # Torso
    m_body = trimesh.creation.cylinder(radius=0.045, height=0.16, sections=12)
    m_body.apply_translation([m_cx, 2.05, m_cz])
    monkey_parts.append(m_body)
    # Left and Right Arms wrapped around vertical stile
    for da in [-0.042, 0.042]:
        m_arm = trimesh.creation.cylinder(radius=0.016, height=0.12, sections=8)
        m_arm.apply_transform(trimesh.transformations.rotation_matrix(np.radians(65.0), [0, 1, 0]))
        m_arm.apply_translation([m_cx + da, 2.11, m_cz + 0.035])
        monkey_parts.append(m_arm)
    # Left and Right Legs wrapped around vertical stile
    for dl in [-0.038, 0.038]:
        m_leg = trimesh.creation.cylinder(radius=0.018, height=0.14, sections=8)
        m_leg.apply_transform(trimesh.transformations.rotation_matrix(np.radians(50.0), [0, 1, 0]))
        m_leg.apply_translation([m_cx + dl, 1.97, m_cz + 0.035])
        monkey_parts.append(m_leg)
    # Tail curled downwards
    m_tail = trimesh.creation.cylinder(radius=0.010, height=0.18, sections=8)
    m_tail.apply_transform(trimesh.transformations.rotation_matrix(np.radians(-25.0), [1, 0, 0]))
    m_tail.apply_translation([m_cx, 1.91, m_cz - 0.02])
    monkey_parts.append(m_tail)

    plush_monkey = trimesh.util.concatenate(monkey_parts)
    plush_monkey.visual.material = mat_plush
    scene.add_geometry(plush_monkey, node_name="screen_plush_monkey")

    # -------------------------------------------------------------
    # 7. North Wall (Z = 2.55m): Coastal Mural, Breakfast Nook & Kitchen Doorway
    # -------------------------------------------------------------
    print("[7/12] Installing North wall: coastal mural, breakfast nook & kitchen arch...")
    # 1. Mediterranean Coastal Terrace Landscape Mural (directly behind fretwork screen)
    mural_x0, mural_x1 = screen_x0, x_max  # [0.85, 1.85m]
    mural_mesh = build_textured_quad(
        p0=[mural_x0, z_max], p1=[mural_x1, z_max],
        y0=0.00, y1=ceiling_y,
        uv_scale=(1.0, 1.0),
        material=mat_mural,
        reverse_normal=True,
        double_sided=True
    )
    scene.add_geometry(mural_mesh, node_name="coastal_mural_wall")

    # Dark moulding frame around coastal mural
    scene.add_geometry(build_textured_box([mural_x1 - mural_x0, 0.05, 0.025], [(mural_x0 + mural_x1)/2, ceiling_y - 0.025, z_max - 0.015], material=mat_walnut), node_name="mural_frame_top")
    scene.add_geometry(build_textured_box([0.05, ceiling_y, 0.025], [mural_x0 + 0.025, ceiling_y/2, z_max - 0.015], material=mat_walnut), node_name="mural_frame_left")
    scene.add_geometry(build_textured_box([0.05, ceiling_y, 0.025], [mural_x1 - 0.025, ceiling_y/2, z_max - 0.015], material=mat_walnut), node_name="mural_frame_right")

    # 2. Breakfast Nook Counter & Tuscan Fresco Mural (directly to the right of the screen)
    bar_x0, bar_x1 = -0.15, 0.75  # width 0.90m
    bar_cx = (bar_x0 + bar_x1) / 2.0  # 0.30m
    bar_z = z_max - 0.20  # 2.35m
    bar_top = build_textured_box([bar_x1 - bar_x0, 0.035, 0.35], [bar_cx, 0.90, bar_z], material=mat_white_lacq)
    scene.add_geometry(bar_top, node_name="breakfast_counter_top")

    for bx in [bar_cx - 0.25, bar_cx + 0.25]:
        bracket = build_textured_box([0.05, 0.28, 0.22], [bx, 0.74, bar_z + 0.05], material=mat_walnut)
        scene.add_geometry(bracket, node_name=f"bar_bracket_{bx:.2f}")

    nook_wall = build_textured_quad(
        p0=[bar_x0 + 0.03, z_max - 0.01], p1=[bar_x1 - 0.03, z_max - 0.01],
        y0=0.94, y1=2.18,
        uv_scale=(1.0, 1.0),
        material=mat_nook,
        reverse_normal=True
    )
    scene.add_geometry(nook_wall, node_name="breakfast_nook_mural")

    # Dark Walnut Overhead Canopy
    canopy = build_textured_box([bar_x1 - bar_x0 + 0.08, 0.06, 0.38], [bar_cx, 2.22, bar_z], material=mat_walnut)
    scene.add_geometry(canopy, node_name="bar_overhead_canopy")
    for bsx in [bar_cx - 0.25, bar_cx, bar_cx + 0.25]:
        scene.add_geometry(
            build_colored_cylinder(0.035, 0.012, [bsx, 2.18, bar_z], material=mat_white_lacq),
            node_name=f"canopy_spotlight_{bsx:.2f}"
        )

    # 3. Mid Wall Segment between Kitchen Opening and Breakfast Nook
    k_mid = build_textured_quad(
        p0=[-0.45, z_max], p1=[bar_x0, z_max],
        y0=0.00, y1=ceiling_y,
        material=mat_plaster,
        reverse_normal=True,
        double_sided=True
    )
    scene.add_geometry(k_mid, node_name="kitchen_wall_mid")

    # -------------------------------------------------------------
    # 8. Kitchen Doorway Opening & 3D Walkthrough Corridor Assembly
    # -------------------------------------------------------------
    kitchen_x0, kitchen_x1 = -1.45, -0.45
    k_width = kitchen_x1 - kitchen_x0  # 1.00m generous passage width
    k_depth = 1.25                      # Deep 1.25m architectural passage into kitchen
    k_z_end = z_max + k_depth          # 3.80m
    k_cx = (kitchen_x0 + kitchen_x1) / 2.0  # -0.95m

    # North Wall Segments around Kitchen Opening
    # 1. Wall to left of kitchen opening (West)
    k_wall_w = build_textured_quad(p0=[x_min, z_max], p1=[kitchen_x0, z_max], y0=0.00, y1=ceiling_y, material=mat_plaster, reverse_normal=True, double_sided=True)
    scene.add_geometry(k_wall_w, node_name="kitchen_wall_left")
    # 2. Lintel wall above kitchen opening (from Y=door_h=2.07m to ceiling_y=2.60m)
    k_lintel = build_textured_quad(p0=[kitchen_x0, z_max], p1=[kitchen_x1, z_max], y0=door_h, y1=ceiling_y, material=mat_plaster, reverse_normal=True, double_sided=True)
    scene.add_geometry(k_lintel, node_name="kitchen_lintel")
    # 3. Wall between kitchen opening and coastal mural (East)
    k_mid = build_textured_quad(p0=[kitchen_x1, z_max], p1=[mural_x0, z_max], y0=0.00, y1=ceiling_y, material=mat_plaster, reverse_normal=True, double_sided=True)
    scene.add_geometry(k_mid, node_name="kitchen_wall_mid")

    # 4. 3D Architectural Door Casing Framing Kitchen Opening (at Z = z_max)
    k_casing_t = 0.045
    # Rough-opening jamb linings (10cm depth)
    scene.add_geometry(build_textured_box([k_casing_t, door_h, 0.10], [kitchen_x0 + k_casing_t / 2.0, door_h / 2.0, z_max], material=mat_walnut), node_name="kitchen_casing_l")
    scene.add_geometry(build_textured_box([k_casing_t, door_h, 0.10], [kitchen_x1 - k_casing_t / 2.0, door_h / 2.0, z_max], material=mat_walnut), node_name="kitchen_casing_r")
    # Top header jamb (seals the bottom of the lintel at Y = 2.07m, eliminating any horizontal gap)
    scene.add_geometry(build_textured_box([k_width, 0.045, 0.10], [k_cx, door_h + 0.0225, z_max], material=mat_walnut), node_name="kitchen_casing_top")

    # Room-Side Architrave Mouldings (projecting 1.5cm into living room at Z = z_max - 0.015m)
    k_arch_z = z_max - 0.015
    scene.add_geometry(build_textured_box([0.06, door_h + 0.05, 0.025], [kitchen_x0 - 0.03, (door_h + 0.05) / 2.0, k_arch_z], material=mat_walnut), node_name="kitchen_arch_l")
    scene.add_geometry(build_textured_box([0.06, door_h + 0.05, 0.025], [kitchen_x1 + 0.03, (door_h + 0.05) / 2.0, k_arch_z], material=mat_walnut), node_name="kitchen_arch_r")
    scene.add_geometry(build_textured_box([k_width + 0.14, 0.06, 0.025], [k_cx, door_h + 0.03, k_arch_z], material=mat_walnut), node_name="kitchen_arch_top")

    # Classical Plinth Blocks at base of architraves
    scene.add_geometry(build_textured_box([0.08, 0.12, 0.032], [kitchen_x0 - 0.03, 0.06, k_arch_z - 0.003], material=mat_walnut), node_name="kitchen_plinth_l")
    scene.add_geometry(build_textured_box([0.08, 0.12, 0.032], [kitchen_x1 + 0.03, 0.06, k_arch_z - 0.003], material=mat_walnut), node_name="kitchen_plinth_r")

    # Solid Dark Walnut Floor Threshold Sill across kitchen entrance (clean floor transition, zero seams)
    scene.add_geometry(build_textured_box([k_width + 0.08, 0.014, 0.08], [k_cx, 0.007, z_max], material=mat_walnut), node_name="kitchen_threshold")

    # 5. Kitchen 3D Corridor Enclosure (Floor, Ceiling, Side Walls & Deep Interior)
    # Kitchen corridor floor (matching Breccia marble tile extending to Z = 3.80m)
    k_floor = build_horizontal_quad(
        x_range=[kitchen_x0, kitchen_x1],
        z_range=[z_max, k_z_end],
        y=0.00,
        material=mat_floor,
        double_sided=True
    )
    scene.add_geometry(k_floor, node_name="kitchen_alcove_floor")

    # Kitchen corridor ceiling (at full ceiling height Y = 2.60m)
    k_ceil = build_horizontal_quad(
        x_range=[kitchen_x0, kitchen_x1],
        z_range=[z_max, k_z_end],
        y=ceiling_y,
        material=mat_plaster,
        facing_down=True,
        double_sided=True
    )
    scene.add_geometry(k_ceil, node_name="kitchen_alcove_ceiling")

    # 2 Recessed LED Downlights in kitchen ceiling casting realistic illumination
    scene.add_geometry(build_colored_cylinder(0.045, 0.012, [k_cx, ceiling_y - 0.01, 2.95], material=mat_white_lacq), node_name="kitchen_spotlight_1")
    scene.add_geometry(build_colored_cylinder(0.045, 0.012, [k_cx, ceiling_y - 0.01, 3.45], material=mat_white_lacq), node_name="kitchen_spotlight_2")

    # Kitchen corridor West wall (spans full Y=0.00 to ceiling_y=2.60m)
    k_side_w = build_textured_quad(
        p0=[kitchen_x0, z_max], p1=[kitchen_x0, k_z_end],
        y0=0.00, y1=ceiling_y,
        material=mat_plaster,
        reverse_normal=True,
        double_sided=True
    )
    scene.add_geometry(k_side_w, node_name="kitchen_alcove_wall_w")
    # Baseboard skirting along West passage wall
    scene.add_geometry(build_textured_box([skirt_t, skirt_h, k_depth], [kitchen_x0 + skirt_t/2.0, skirt_h/2.0, (z_max + k_z_end)/2.0], material=mat_walnut), node_name="kitchen_skirt_w")
    # Wall switch panel inside kitchen passage
    scene.add_geometry(build_textured_box([0.015, 0.16, 0.10], [kitchen_x0 + 0.01, 1.20, 2.80], material=mat_white_lacq), node_name="kitchen_switch_panel")

    # Kitchen corridor East wall
    k_side_e = build_textured_quad(
        p0=[kitchen_x1, k_z_end], p1=[kitchen_x1, z_max],
        y0=0.00, y1=ceiling_y,
        material=mat_plaster,
        reverse_normal=True,
        double_sided=True
    )
    scene.add_geometry(k_side_e, node_name="kitchen_alcove_wall_e")

    # 6. Built-in 3D Modular Kitchen Elements along East Wall (X = kitchen_x1)
    k_counter_w = 0.35
    k_counter_l = 1.15
    k_counter_cz = 3.225
    k_counter_cx = kitchen_x1 - k_counter_w / 2.0

    # Polished Black Granite Kitchen Countertop (Y in [0.86, 0.90m])
    scene.add_geometry(
        build_textured_box([k_counter_w, 0.04, k_counter_l], [k_counter_cx, 0.88, k_counter_cz], material=mat_speaker),
        node_name="kitchen_countertop"
    )
    # Dark Walnut Lower Modular Cabinetry (Y in [0.08, 0.86m])
    scene.add_geometry(
        build_textured_box([k_counter_w - 0.02, 0.78, k_counter_l], [k_counter_cx + 0.01, 0.47, k_counter_cz], material=mat_walnut),
        node_name="kitchen_lower_cabinets"
    )
    # Recessed Toe-Kick Plinth (Y in [0.00, 0.08m])
    scene.add_geometry(
        build_textured_box([k_counter_w - 0.05, 0.08, k_counter_l], [k_counter_cx + 0.025, 0.04, k_counter_cz], material=mat_speaker),
        node_name="kitchen_toe_kick"
    )
    # Brushed Chrome Cabinet Pull Handles along front face
    scene.add_geometry(build_textured_box([0.012, 0.015, 0.16], [k_counter_cx - k_counter_w/2.0 - 0.006, 0.70, 2.90], material=mat_chrome), node_name="kitchen_handle_1")
    scene.add_geometry(build_textured_box([0.012, 0.015, 0.16], [k_counter_cx - k_counter_w/2.0 - 0.006, 0.70, 3.25], material=mat_chrome), node_name="kitchen_handle_2")
    scene.add_geometry(build_textured_box([0.012, 0.015, 0.16], [k_counter_cx - k_counter_w/2.0 - 0.006, 0.70, 3.60], material=mat_chrome), node_name="kitchen_handle_3")

    # Stainless Steel Recessed Sink Basin & Chrome Gooseneck Faucet
    scene.add_geometry(
        build_textured_box([0.24, 0.02, 0.34], [k_counter_cx, 0.895, 3.20], material=mat_chrome),
        node_name="kitchen_sink_basin"
    )
    # Chrome Mixer Faucet Body & Spout
    scene.add_geometry(build_colored_cylinder(0.010, 0.20, [kitchen_x1 - 0.08, 1.00, 3.20], material=mat_chrome), node_name="kitchen_faucet_body")
    scene.add_geometry(build_textured_box([0.08, 0.014, 0.014], [kitchen_x1 - 0.12, 1.09, 3.20], material=mat_chrome), node_name="kitchen_faucet_spout")

    # Tiled Splashback Wall Panel (Y in [0.90, 1.50m])
    k_splash = build_textured_quad(
        p0=[kitchen_x1 - 0.002, 2.65], p1=[kitchen_x1 - 0.002, k_z_end],
        y0=0.90, y1=1.50,
        uv_scale=(2.0, 1.0),
        material=mat_white_lacq,
        reverse_normal=True,
        double_sided=True
    )
    scene.add_geometry(k_splash, node_name="kitchen_tiled_splashback")

    # Upper White Lacquer Modular Wall Cabinets (Y in [1.50, 2.30m], depth 0.28m)
    scene.add_geometry(
        build_textured_box([0.28, 0.80, k_counter_l], [kitchen_x1 - 0.14, 1.90, k_counter_cz], material=mat_white_lacq),
        node_name="kitchen_upper_cabinets"
    )
    # Under-Cabinet Warm LED Task Lighting Strip (Y = 1.49m)
    scene.add_geometry(
        build_textured_box([0.26, 0.015, k_counter_l - 0.04], [kitchen_x1 - 0.14, 1.492, k_counter_cz], material=mat_cove_glow),
        node_name="kitchen_under_cabinet_light"
    )

    # 7. Solid Plaster Back Barrier Wall at Z = k_z_end (spans full Y=0.00 to ceiling_y=2.60m)
    # Completely prevents any rays from escaping into black space!
    k_back_wall = build_textured_quad(
        p0=[kitchen_x0 - 0.05, k_z_end], p1=[kitchen_x1 + 0.05, k_z_end],
        y0=0.00, y1=ceiling_y,
        material=mat_plaster,
        reverse_normal=True,
        double_sided=True
    )
    scene.add_geometry(k_back_wall, node_name="kitchen_alcove_back_wall")

    # Full-Height Photographic Kitchen Backdrop (spans full Y=0.00 to ceiling_y=2.60m at Z = k_z_end - 0.005m)
    # Perfectly centered full kitchen interior with zero yellow blocking wall
    kitchen_backdrop = build_textured_quad(
        p0=[kitchen_x0 - 0.02, k_z_end - 0.005], p1=[kitchen_x1 + 0.02, k_z_end - 0.005],
        y0=0.00, y1=ceiling_y,
        uv_scale=(1.0, 1.0),
        material=mat_kitchen,
        reverse_normal=True,
        double_sided=True
    )
    scene.add_geometry(kitchen_backdrop, node_name="kitchen_interior_backdrop")
    # -------------------------------------------------------------
    # 11. Assembly & GLB Export
    # -------------------------------------------------------------
    print("[11/12] Exporting photorealistic GLB scene...")
    os.makedirs(os.path.dirname(out_glb_path), exist_ok=True)
    glb_bytes = scene.export(file_type="glb")
    with open(out_glb_path, "wb") as f:
        f.write(glb_bytes)

    glb_size_mb = len(glb_bytes) / (1024 * 1024)
    bounds = scene.bounds

    print("=" * 68)
    print(f" SUCCESS: Generated Photorealistic Model: {out_glb_path}")
    print(f" File Size: {glb_size_mb:.2f} MiB (Constraint <= 20.0 MiB)")
    print(f" Geometric Bounds:\n X: [{bounds[0][0]:.2f}, {bounds[1][0]:.2f}] m")
    print(f" Y: [{bounds[0][1]:.2f}, {bounds[1][1]:.2f}] m (Floor datum: 0.00m, Ceiling: {ceiling_y:.2f}m)")
    print(f" Z: [{bounds[0][2]:.2f}, {bounds[1][2]:.2f}] m")
    print(f" Total Geometries: {len(scene.geometry)}")
    print(f" Elapsed: {time.time() - t0:.2f}s")
    print("=" * 68)

    # -------------------------------------------------------------
    # 12. Update manifest.json
    # -------------------------------------------------------------
    print("[12/12] Updating scene/manifest.json...")
    if os.path.exists(manifest_path):
        with open(manifest_path, "r") as f:
            manifest = json.load(f)

        manifest["ceiling_height_m"] = round(ceiling_y, 2)
        manifest["bounds"] = {
            "x_min_m": round(float(x_min - 0.20), 2),
            "x_max_m": round(float(x_max + 0.20), 2),
            "y_min_m": -0.05,
            "y_max_m": round(float(ceiling_y + 0.20), 2),
            "z_min_m": round(float(z_min - 0.20), 2),
            "z_max_m": round(float(z_max + 0.35), 2)
        }

        # Sync visual_to_world_matrix_4x4 from processed data if available
        v2w_file = Path("data/processed/living/visual_to_world.json")
        if v2w_file.exists():
            with open(v2w_file, "r") as vf:
                v2w_obj = json.load(vf)
                if "visual_to_world_matrix" in v2w_obj:
                    manifest["visual_to_world_matrix_4x4"] = v2w_obj["visual_to_world_matrix"]

        total_verts = sum(len(g.vertices) for g in scene.geometry.values() if hasattr(g, 'vertices'))
        total_faces = sum(len(g.faces) for g in scene.geometry.values() if hasattr(g, 'faces'))

        for asset in manifest.get("visual_assets", []):
            if asset.get("file") == "visual/living_model.glb":
                asset["vertices"] = total_verts
                asset["faces"] = total_faces
                asset["file_size_mb"] = round(glb_size_mb, 2)
                asset["reconstruction_method"] = "High-Fidelity Phototextured Architectural CAD / BIM Digital Twin (from 5.7K Panoramas)"

        manifest["visual"] = [{
            "name": os.path.basename(out_glb_path),
            "type": "model/gltf-binary",
            "size_bytes": len(glb_bytes),
            "size_mb": round(glb_size_mb, 2),
            "vertices": total_verts,
            "faces": total_faces,
            "features": [
                "Photorealistic Italian Breccia marble floor (Y=0.00m) with normal & roughness PBR maps",
                "Polished marble baseboard skirting (0.08m) running along all wall bases",
                "Ivory Venetian plaster perimeter walls with subtle photographic stipple",
                "Cutaway ceiling (Y=2.60m) with warm LED cove, dual CNC lattice strips, and dual 3D ceiling fans",
                "Ground-truth entrance doorway (strictly 2.07m height) with teak wood grain and brass hardware on North-West wall",
                "Foyer partition screen with dual white laser-cut floral jaali panels and dark walnut shoe bench",
                "Floor-to-ceiling pleated botanical taupe curtains with normal fold ripples & split AC unit",
                "Scenic Mediterranean terrace landscape wall mural on North-East wall with teak moulding frame",
                "Sony Bravia TV entertainment unit with white mounting panel, walnut console, and backlit leaf jaali panel",
                "Chocolate velvet sectional L-sofa lounge with circular mandala embroidery & striped throw cushions",
                "Modern low-profile coffee table with geometric ceramic tile inlay and slotted teak frame",
                "Sideways geometric dark teak room divider partition screen (3D lattice framing)",
                "Breakfast nook counter with white rounded shelf, Tuscan window mural, and spotlight canopy",
                "Kitchen doorway arch with interior perspective backdrop"
            ]
        }]
        with open(manifest_path, "w") as f:
            json.dump(manifest, f, indent=2)
        print("Updated scene/manifest.json successfully.")

    return out_glb_path

if __name__ == "__main__":
    generate_photorealistic_model()
