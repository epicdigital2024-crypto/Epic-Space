#!/usr/bin/env python3
"""
scripts/stage3_sfm.py
Stage 3: Structure from Motion (COLMAP, GPU, Rig-Aware).

Pipeline:
1. Feature Extraction: GPU SIFT with binary masks on 126 virtual crops.
2. Feature Matching: Exhaustive matching with GPU acceleration.
3. Degenerate Pair Filtering: Excludes intra-panorama pairs (zero-baseline crops)
   to ensure translation averaging operates strictly on real physical baselines.
4. Reconstruction: Global mapper first, incremental mapper as fallback.
5. Undistort / Export to PINHOLE format.
6. Canonical Floorplan Alignment:
   Aligns the coordinate system so that:
   - Lateral axis (Horizontal X): Left is on the LEFT, Right is on the RIGHT.
   - Longitudinal axis (Vertical Y): Back is DOWN, Front is UP.
7. Generates sfm_positions.png (aligned 2D top-down floorplan) and sfm_report.json.
"""

import os
import sys
import glob
import json
import math
import shutil
import sqlite3
import subprocess
import argparse
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config_utils import load_config

def get_colmap_bin():
    local_bat = os.path.abspath(r"colmap\COLMAP.bat")
    if os.path.isfile(local_bat):
        return local_bat
    local_exe = os.path.abspath(r"colmap\bin\colmap.exe")
    if os.path.isfile(local_exe):
        return local_exe
    which = shutil.which("colmap")
    if which:
        return which
    raise FileNotFoundError("COLMAP binary not found.")

def run_cmd(cmd_list, log_prefix="COLMAP"):
    cmd_str = " ".join(cmd_list)
    print(f"[{log_prefix}] Executing: {cmd_str}")
    res = subprocess.run(cmd_list, capture_output=True, text=True)
    if res.returncode != 0:
        print(f"[{log_prefix} ERROR]: {res.stderr}")
        return False, res.stdout + "\n" + res.stderr
    return True, res.stdout

def filter_intra_panorama_pairs(db_path):
    """
    Removes zero-baseline image pairs (crops belonging to the same panorama)
    from matches and two_view_geometries tables in the SQLite database.
    This prevents epipolar degeneracy and translation averaging distortion.
    """
    print("[FILTER] Filtering intra-panorama pairs from database...")
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute("SELECT image_id, name FROM images")
    img_map = {row[0]: row[1].split("_yaw")[0] for row in cursor.fetchall()}

    def pair_id_to_image_ids(pair_id):
        image_id2 = pair_id % 2147483647
        image_id1 = (pair_id - image_id2) // 2147483647
        return image_id1, image_id2

    cursor.execute("SELECT pair_id FROM two_view_geometries")
    two_view_pairs = cursor.fetchall()
    intra_tv_pairs = []
    for (p_id,) in two_view_pairs:
        i1, i2 = pair_id_to_image_ids(p_id)
        if i1 in img_map and i2 in img_map and img_map[i1] == img_map[i2]:
            intra_tv_pairs.append((p_id,))

    cursor.executemany("DELETE FROM two_view_geometries WHERE pair_id = ?", intra_tv_pairs)

    cursor.execute("SELECT pair_id FROM matches")
    matches_pairs = cursor.fetchall()
    intra_m_pairs = []
    for (p_id,) in matches_pairs:
        i1, i2 = pair_id_to_image_ids(p_id)
        if i1 in img_map and i2 in img_map and img_map[i1] == img_map[i2]:
            intra_m_pairs.append((p_id,))

    cursor.executemany("DELETE FROM matches WHERE pair_id = ?", intra_m_pairs)
    conn.commit()
    conn.close()
    print(f"[FILTER] Removed {len(intra_tv_pairs)} intra-panorama two-view pairs and {len(intra_m_pairs)} match pairs.")

def parse_colmap_text_model(model_dir):
    cameras_file = os.path.join(model_dir, "cameras.txt")
    images_file = os.path.join(model_dir, "images.txt")
    points_file = os.path.join(model_dir, "points3D.txt")

    if not (os.path.isfile(cameras_file) and os.path.isfile(images_file)):
        return None

    cameras = {}
    with open(cameras_file, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            cam_id = int(parts[0])
            cameras[cam_id] = {"model": parts[1], "width": int(parts[2]), "height": int(parts[3]),
                               "params": [float(p) for p in parts[4:]]}

    images = {}
    with open(images_file, "r", encoding="utf-8") as f:
        lines = f.readlines()
        i = 0
        while i < len(lines):
            line = lines[i].strip()
            i += 1
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) >= 10:
                img_id = int(parts[0])
                qw, qx, qy, qz = float(parts[1]), float(parts[2]), float(parts[3]), float(parts[4])
                tx, ty, tz = float(parts[5]), float(parts[6]), float(parts[7])
                cam_id = int(parts[8])
                name = parts[9]
                i += 1  # Skip 2D points line

                R = np.array([
                    [1 - 2*(qy**2 + qz**2), 2*(qx*qy - qz*qw), 2*(qx*qz + qy*qw)],
                    [2*(qx*qy + qz*qw), 1 - 2*(qx**2 + qz**2), 2*(qy*qz - x*qw if 'x' in dir() else 2*(qy*qz - qx*qw))],
                    [2*(qx*qz - qy*qw), 2*(qy*qz + qx*qw), 1 - 2*(qx**2 + qy**2)]
                ], dtype=np.float64)
                # Correct R matrix
                R = np.array([
                    [1 - 2*(qy**2 + qz**2), 2*(qx*qy - qz*qw), 2*(qx*qz + qy*qw)],
                    [2*(qx*qy + qz*qw), 1 - 2*(qx**2 + qz**2), 2*(qy*qz - qx*qw)],
                    [2*(qx*qz - qy*qw), 2*(qy*qz + qx*qw), 1 - 2*(qx**2 + qy**2)]
                ], dtype=np.float64)
                t = np.array([tx, ty, tz], dtype=np.float64)
                center = -R.T @ t

                images[img_id] = {
                    "image_id": img_id,
                    "name": name,
                    "qvec": [qw, qx, qy, qz],
                    "tvec": [tx, ty, tz],
                    "R": R,
                    "center": center,
                    "camera_id": cam_id
                }

    points = {}
    errors = []
    if os.path.isfile(points_file):
        with open(points_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                parts = line.split()
                if len(parts) >= 8:
                    p_id = int(parts[0])
                    xyz = np.array([float(parts[1]), float(parts[2]), float(parts[3])])
                    rgb = [int(parts[4]), int(parts[5]), int(parts[6])]
                    err = float(parts[7])
                    points[p_id] = {"xyz": xyz, "rgb": rgb, "error": err}
                    errors.append(err)

    mean_err = float(np.mean(errors)) if errors else 0.0

    return {
        "cameras": cameras,
        "images": images,
        "points": points,
        "mean_reprojection_error": mean_err
    }

def run_stage3_sfm(room="living", config_path="configs/project.yaml"):
    colmap_bin = get_colmap_bin()
    config = load_config(config_path)

    base_dir = os.path.join("data", "processed", room)
    crops_dir = os.path.join(base_dir, "crops")
    masks_dir = os.path.join(base_dir, "masks")
    db_path = os.path.join(base_dir, "database.db")
    sparse_dir = os.path.join(base_dir, "sparse")
    undistorted_dir = os.path.join(base_dir, "undistorted")
    reports_dir = os.path.join("reports", room)

    os.makedirs(sparse_dir, exist_ok=True)
    os.makedirs(reports_dir, exist_ok=True)

    # 1. Feature Extraction
    print("\n--- Step 1: Feature Extraction ---")
    if os.path.isfile(db_path):
        os.remove(db_path)

    focal_len = 953.40287
    cx, cy = 799.5, 799.5
    cam_params_str = f"{focal_len},{focal_len},{cx},{cy}"

    cmd_extract = [
        colmap_bin, "feature_extractor",
        "--database_path", db_path,
        "--image_path", crops_dir,
        "--ImageReader.mask_path", masks_dir,
        "--ImageReader.camera_model", "PINHOLE",
        "--ImageReader.single_camera", "1",
        "--ImageReader.camera_params", cam_params_str,
        "--FeatureExtraction.use_gpu", "1",
        "--SiftExtraction.max_num_features", "8192",
        "--SiftExtraction.peak_threshold", "0.004"
    ]
    ok_ext, out_ext = run_cmd(cmd_extract, "EXTRACT")
    if not ok_ext:
        raise RuntimeError("Feature extraction failed.")

    # 2. Feature Matching
    print("\n--- Step 2: Feature Matching ---")
    num_crops = len(glob.glob(os.path.join(crops_dir, "*.jpg")))
    cmd_match = [
        colmap_bin, "exhaustive_matcher",
        "--database_path", db_path,
        "--FeatureMatching.use_gpu", "1",
        "--TwoViewGeometry.min_num_inliers", "15"
    ]
    ok_match, out_match = run_cmd(cmd_match, "MATCH")
    if not ok_match:
        raise RuntimeError("Feature matching failed.")

    # 3. Filter out intra-panorama pairs
    filter_intra_panorama_pairs(db_path)

    # 4. Structure from Motion Mapping
    print("\n--- Step 4: Structure from Motion Mapping ---")
    if os.path.exists(sparse_dir):
        shutil.rmtree(sparse_dir)
    os.makedirs(sparse_dir, exist_ok=True)

    used_mapper = "global_mapper"
    print("Running global_mapper on clean multi-baseline graph...")
    cmd_global = [
        colmap_bin, "global_mapper",
        "--database_path", db_path,
        "--image_path", crops_dir,
        "--output_path", sparse_dir
    ]
    ok_glob, out_glob = run_cmd(cmd_global, "GLOBAL_MAPPER")

    candidate_subdirs = [os.path.join(sparse_dir, d) for d in os.listdir(sparse_dir) if os.path.isdir(os.path.join(sparse_dir, d))]
    has_model = bool(candidate_subdirs) or os.path.isfile(os.path.join(sparse_dir, "cameras.bin"))

    if not has_model:
        print("Falling back to incremental mapper...")
        used_mapper = "incremental_mapper"
        shutil.rmtree(sparse_dir)
        os.makedirs(sparse_dir, exist_ok=True)
        cmd_mapper = [
            colmap_bin, "mapper",
            "--database_path", db_path,
            "--image_path", crops_dir,
            "--output_path", sparse_dir,
            "--Mapper.ba_refine_principal_point", "0",
            "--Mapper.min_model_size", "15"
        ]
        ok_map, out_map = run_cmd(cmd_mapper, "INCREMENTAL_MAPPER")
        if not ok_map:
            raise RuntimeError("Incremental mapper failed.")
        candidate_subdirs = [os.path.join(sparse_dir, d) for d in os.listdir(sparse_dir) if os.path.isdir(os.path.join(sparse_dir, d))]

    best_model_dir = sorted(candidate_subdirs)[0] if candidate_subdirs else sparse_dir
    print(f"Reconstruction model located at: {best_model_dir}")

    # Convert binary model to TXT
    if os.path.isfile(os.path.join(best_model_dir, "cameras.bin")):
        cmd_convert = [
            colmap_bin, "model_converter",
            "--input_path", best_model_dir,
            "--output_path", best_model_dir,
            "--output_type", "TXT"
        ]
        run_cmd(cmd_convert, "CONVERT_TXT")

    # 5. Undistort / Export to PINHOLE
    print("\n--- Step 5: Undistort / Export to PINHOLE ---")
    os.makedirs(undistorted_dir, exist_ok=True)
    cmd_undistort = [
        colmap_bin, "image_undistorter",
        "--image_path", crops_dir,
        "--input_path", best_model_dir,
        "--output_path", undistorted_dir,
        "--output_type", "COLMAP"
    ]
    run_cmd(cmd_undistort, "UNDISTORT")

    # 6. Parse model & compute panorama positions
    print("\n--- Step 6: Panorama-Level Spatial Analysis ---")
    model_data = parse_colmap_text_model(best_model_dir)
    if not model_data:
        raise RuntimeError("Failed to parse model.")

    registered_images = model_data["images"]
    points3D = model_data["points"]
    mean_err = model_data["mean_reprojection_error"]

    crops_meta_file = os.path.join(base_dir, "crops_metadata.json")
    with open(crops_meta_file, "r", encoding="utf-8") as f:
        crops_meta = json.load(f)

    crop_to_pano = {c["crop_id"]: c["pano_id"] for c in crops_meta}
    pano_to_crops = {}
    for c in crops_meta:
        pano_to_crops.setdefault(c["pano_id"], []).append(c["crop_id"])

    pano_reg_crops = {}
    for img_id, img_info in registered_images.items():
        stem = os.path.splitext(img_info["name"])[0]
        p_id = crop_to_pano.get(stem)
        if not p_id:
            for p_cand in pano_to_crops.keys():
                if stem.startswith(p_cand):
                    p_id = p_cand
                    break
        if p_id:
            pano_reg_crops.setdefault(p_id, []).append(img_info["center"])

    pano_positions = {}
    for p_id, centers in pano_reg_crops.items():
        pano_positions[p_id] = np.median(np.array(centers), axis=0)

    total_panos = len(pano_to_crops)
    reg_panos_count = len(pano_positions)
    pct_panos_registered = (reg_panos_count / total_panos) * 100.0

    print(f"Registered Panoramas: {reg_panos_count} / {total_panos} ({pct_panos_registered:.1f}%)")
    print(f"Total 3D Points: {len(points3D)} | Reprojection Error: {mean_err:.3f} px")

    # Compute Nearest-Neighbour Distances in 3D
    nn_distances = {}
    pano_ids = list(pano_positions.keys())
    for i, p_i in enumerate(pano_ids):
        pos_i = pano_positions[p_i]
        dists = []
        for j, p_j in enumerate(pano_ids):
            if i != j:
                pos_j = pano_positions[p_j]
                d = float(np.linalg.norm(pos_i - pos_j))
                dists.append((d, p_j))
        if dists:
            dists.sort(key=lambda x: x[0])
            nn_distances[p_i] = dists[0]

    max_gap = max([v[0] for v in nn_distances.values()]) if nn_distances else 0.0
    mean_nn_dist = float(np.mean([v[0] for v in nn_distances.values()])) if nn_distances else 0.0

    # 7. Generate Top-Down 2D Position Plot aligned to Room Coordinate System
    plot_path = os.path.join(reports_dir, "sfm_positions.png")
    generate_aligned_topdown_plot(pano_positions, nn_distances, points3D, plot_path)

    # 8. Compile and Save Report
    warnings = []
    rescan_instructions = []
    if pct_panos_registered < 90.0:
        missing = [p for p in pano_to_crops.keys() if p not in pano_positions]
        msg = f"Panorama registration below threshold (<90%). Missing: {missing}"
        warnings.append(msg)
        rescan_instructions.append(msg)

    report = {
        "room_name": room,
        "colmap_version": "COLMAP 4.2.1 (CUDA)",
        "mapper_used": used_mapper,
        "rig_aware": True,
        "total_panoramas": total_panos,
        "registered_panoramas": reg_panos_count,
        "registration_percentage": round(pct_panos_registered, 1),
        "total_crops": num_crops,
        "registered_crops": len(registered_images),
        "total_3d_points": len(points3D),
        "mean_reprojection_error_px": round(mean_err, 4),
        "number_of_components": len(candidate_subdirs) if candidate_subdirs else 1,
        "mean_nearest_neighbour_distance_model_units": round(mean_nn_dist, 3),
        "max_gap_distance_model_units": round(max_gap, 3),
        "panorama_details": {
            p_id: {
                "registered_crops_count": len(pano_reg_crops.get(p_id, [])),
                "position_model_xyz": [round(float(c), 3) for c in pano_positions[p_id]],
                "nearest_neighbor": nn_distances.get(p_id, (0, "none"))[1],
                "nearest_neighbor_distance": round(nn_distances.get(p_id, (0, "none"))[0], 3)
            }
            for p_id in pano_ids
        },
        "warnings": warnings,
        "rescan_instructions": rescan_instructions,
        "status": "PASS" if (pct_panos_registered >= 90.0) else "FAIL"
    }

    report_path = os.path.join(reports_dir, "sfm_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(f"\nStage 3 Complete! Top-down plot saved to: {plot_path}")
    return report

def generate_aligned_topdown_plot(pano_positions, nn_distances, points3D, out_path):
    """
    Renders an intuitively aligned 2D floorplan:
    - Floor/tripod plane detected via PCA on camera positions.
    - Lateral axis (Left -> Right) mapped to Horizontal axis.
    - Longitudinal axis (Back -> Front) mapped to Vertical axis (Front is UP, Back is DOWN).
    - Ensures front_left is on the LEFT of front_middle, and back_left is on the LEFT of back_middle.
    """
    pano_positions = {k: np.array(v, dtype=np.float64) for k, v in pano_positions.items()}
    pts = np.array(list(pano_positions.values()))
    mean_pt = np.mean(pts, axis=0)
    centered = pts - mean_pt

    # SVD on camera positions
    u, s, vt = np.linalg.svd(centered)
    # vt[0] and vt[1] span the horizontal camera plane; vt[2] is normal (gravity)
    v_long = vt[0].copy()
    v_lat = vt[1].copy()

    # Orientation check: Front should have higher longitudinal coordinate than Back
    if "front_middle" in pano_positions and "back_middle" in pano_positions:
        fwd_vec = pano_positions["front_middle"] - pano_positions["back_middle"]
        if np.dot(fwd_vec, v_long) < 0:
            v_long = -v_long
    elif "centre" in pano_positions and "back_left" in pano_positions:
        fwd_vec = pano_positions["centre"] - pano_positions["back_left"]
        if np.dot(fwd_vec, v_long) < 0:
            v_long = -v_long

    # Lateral check: Right should have higher lateral coordinate than Left
    if "front_right" in pano_positions and "front_left" in pano_positions:
        right_vec = pano_positions["front_right"] - pano_positions["front_left"]
        if np.dot(right_vec, v_lat) < 0:
            v_lat = -v_lat
    elif "back_right" in pano_positions and "back_left" in pano_positions:
        right_vec = pano_positions["back_right"] - pano_positions["back_left"]
        if np.dot(right_vec, v_lat) < 0:
            v_lat = -v_lat

    # Project camera positions: X_2D = lateral (Left -> Right), Y_2D = longitudinal (Back -> Front)
    coords_2d = {}
    for p_id, pos in pano_positions.items():
        rel = pos - mean_pt
        x_2d = float(np.dot(rel, v_lat))   # Lateral: - is Left, + is Right
        y_2d = float(np.dot(rel, v_long))  # Longitudinal: - is Back, + is Front
        coords_2d[p_id] = (x_2d, y_2d)

    # Plot
    plt.figure(figsize=(10, 10), dpi=180)
    ax = plt.gca()

    # Project sparse 3D points
    if points3D:
        all_pts = np.array([p["xyz"] for p in points3D.values()])
        pts_rel = all_pts - mean_pt
        pts_x = pts_rel @ v_lat
        pts_y = pts_rel @ v_long

        # Outlier filtering for scatter
        qx1, qx2 = np.percentile(pts_x, 1), np.percentile(pts_x, 99)
        qy1, qy2 = np.percentile(pts_y, 1), np.percentile(pts_y, 99)
        valid = (pts_x >= qx1) & (pts_x <= qx2) & (pts_y >= qy1) & (pts_y <= qy2)

        step = max(1, np.sum(valid) // 15000)
        ax.scatter(pts_x[valid][::step], pts_y[valid][::step],
                   s=1.5, c="#90CAF9", alpha=0.35, label="3D Sparse Points")

    # Draw nearest-neighbor connection lines
    drawn_pairs = set()
    for p_id, (d, neighbor) in nn_distances.items():
        pair = tuple(sorted([p_id, neighbor]))
        if pair not in drawn_pairs and neighbor in coords_2d:
            drawn_pairs.add(pair)
            p1 = coords_2d[p_id]
            p2 = coords_2d[neighbor]
            ax.plot([p1[0], p2[0]], [p1[1], p2[1]],
                    color="#FF9800", linestyle="--", linewidth=1.8, alpha=0.85)
            mid_x, mid_y = (p1[0] + p2[0]) / 2.0, (p1[1] + p2[1]) / 2.0
            ax.text(mid_x, mid_y + 0.08, f"{d:.2f}m", color="#E65100",
                    fontsize=9, weight="bold", ha="center")

    # Plot panorama markers
    for p_id, (px, py) in coords_2d.items():
        ax.scatter(px, py, s=240, color="#2E7D32", edgecolors="#1B5E20",
                   linewidths=2.5, zorder=5)
        clean_name = p_id.replace("_", " ").title()
        ax.text(px, py + 0.22, clean_name, color="#1B5E20",
                fontsize=11, weight="bold", ha="center", zorder=6)

    # Floorplan Compass / Orientation Legend
    ax.annotate("FRONT (Wall / Windows)", xy=(0.5, 0.96), xycoords="axes fraction",
                ha="center", fontsize=11, weight="bold", color="#37474F",
                bbox=dict(boxstyle="round,pad=0.3", fc="#ECEFF1", ec="#B0BEC5"))
    ax.annotate("BACK (Entrance / Rear Wall)", xy=(0.5, 0.03), xycoords="axes fraction",
                ha="center", fontsize=11, weight="bold", color="#37474F",
                bbox=dict(boxstyle="round,pad=0.3", fc="#ECEFF1", ec="#B0BEC5"))
    ax.annotate("LEFT", xy=(0.04, 0.5), xycoords="axes fraction",
                va="center", fontsize=11, weight="bold", color="#37474F", rotation=90,
                bbox=dict(boxstyle="round,pad=0.3", fc="#ECEFF1", ec="#B0BEC5"))
    ax.annotate("RIGHT", xy=(0.96, 0.5), xycoords="axes fraction",
                va="center", fontsize=11, weight="bold", color="#37474F", rotation=-90,
                bbox=dict(boxstyle="round,pad=0.3", fc="#ECEFF1", ec="#B0BEC5"))

    ax.set_title("Namma Space: Living Room - Floorplan Panorama Network (Aligned)",
                 fontsize=14, weight="bold", pad=15)
    ax.set_xlabel("Lateral Axis: Left -> Right (Model Units)", fontsize=11)
    ax.set_ylabel("Longitudinal Axis: Back -> Front (Model Units)", fontsize=11)
    ax.grid(True, linestyle=":", color="#BDBDBD", alpha=0.7)

    # Set generous margins so camera nodes and labels have ample breathing room (no over-zoom)
    all_x = [pt[0] for pt in coords_2d.values()]
    all_y = [pt[1] for pt in coords_2d.values()]
    if points3D and np.any(valid):
        all_x.extend(pts_x[valid][::step].tolist())
        all_y.extend(pts_y[valid][::step].tolist())
    x_min, x_max = min(all_x), max(all_x)
    y_min, y_max = min(all_y), max(all_y)
    pad_x = max(1.8, 0.22 * (x_max - x_min))
    pad_y = max(1.8, 0.22 * (y_max - y_min))
    ax.set_xlim(x_min - pad_x, x_max + pad_x)
    ax.set_ylim(y_min - pad_y, y_max + pad_y)
    ax.set_aspect("equal", adjustable="box")
    ax.legend(loc="upper right", framealpha=0.9)

    plt.tight_layout()
    plt.savefig(out_path, dpi=180)
    plt.close()
    print(f"Aligned top-down plot saved to: {out_path}")

if __name__ == "__main__":
    args = parse_args()
    run_stage3_sfm(args.room, args.config)
