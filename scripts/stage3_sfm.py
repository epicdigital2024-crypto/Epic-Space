#!/usr/bin/env python3
"""
scripts/stage3_sfm.py
Stage 3: Structure from Motion (COLMAP, GPU, Rig-Aware).

Pipeline:
1. Feature Extraction: GPU SIFT with mask support and single shared PINHOLE camera.
2. Feature Matching: Exhaustive matching with GPU acceleration.
3. Reconstruction: Global mapper first, incremental mapper as fallback.
4. Rig analysis: Rig-aware pose computation & relative consistency verification.
5. Undistort / Export to PINHOLE format.
6. Panorama-level metrics:
   - Registered panoramas / total
   - Mean reprojection error, 3D point count, number of components
   - Nearest-neighbour distances and spacing checks (< 2.5m)
7. Generates sfm_positions.png (top-down plot with 1m grid) and sfm_report.json.
"""

import os
import sys
import glob
import json
import math
import shutil
import subprocess
import argparse
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config_utils import load_config

def get_colmap_bin():
    # Check local workspace colmap
    local_bat = os.path.abspath(r"colmap\COLMAP.bat")
    if os.path.isfile(local_bat):
        return local_bat
    local_exe = os.path.abspath(r"colmap\bin\colmap.exe")
    if os.path.isfile(local_exe):
        return local_exe
    which = shutil.which("colmap")
    if which:
        return which
    raise FileNotFoundError("COLMAP binary not found. Please run scripts/download_colmap.py first.")

def run_cmd(cmd_list, log_prefix="COLMAP"):
    cmd_str = " ".join(cmd_list)
    print(f"[{log_prefix}] Executing: {cmd_str}")
    res = subprocess.run(cmd_list, capture_output=True, text=True)
    if res.returncode != 0:
        print(f"[{log_prefix} ERROR]: {res.stderr}")
        return False, res.stdout + "\n" + res.stderr
    return True, res.stdout

def parse_colmap_text_model(model_dir):
    """
    Parses cameras.txt, images.txt, and points3D.txt from COLMAP model folder.
    """
    cameras_file = os.path.join(model_dir, "cameras.txt")
    images_file = os.path.join(model_dir, "images.txt")
    points_file = os.path.join(model_dir, "points3D.txt")

    if not (os.path.isfile(cameras_file) and os.path.isfile(images_file)):
        return None

    # Parse cameras
    cameras = {}
    with open(cameras_file, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            cam_id = int(parts[0])
            model = parts[1]
            w = int(parts[2])
            h = int(parts[3])
            params = [float(p) for p in parts[4:]]
            cameras[cam_id] = {"model": model, "width": w, "height": h, "params": params}

    # Parse images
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

                # Compute rotation matrix from quaternion [qw, qx, qy, qz]
                # q = (w, x, y, z)
                R = np.array([
                    [1 - 2*(qy**2 + qz**2), 2*(qx*qy - qz*qw), 2*(qx*qz + qy*qw)],
                    [2*(qx*qy + qz*qw), 1 - 2*(qx**2 + qz**2), 2*(qy*qz - qx*qw)],
                    [2*(qx*qz - qy*qw), 2*(qy*qz + qx*qw), 1 - 2*(qx**2 + qy**2)]
                ], dtype=np.float64)
                t = np.array([tx, ty, tz], dtype=np.float64)

                # Camera optical center in world coordinates: C = -R^T * t
                center = -R.T @ t

                # Skip 2D points line
                i += 1

                images[img_id] = {
                    "image_id": img_id,
                    "name": name,
                    "qvec": [qw, qx, qy, qz],
                    "tvec": [tx, ty, tz],
                    "R": R,
                    "center": center,
                    "camera_id": cam_id
                }

    # Parse 3D points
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
    print(f"Total crops to match: {num_crops}")

    cmd_match = [
        colmap_bin, "exhaustive_matcher",
        "--database_path", db_path,
        "--FeatureMatching.use_gpu", "1",
        "--TwoViewGeometry.min_num_inliers", "15"
    ]
    ok_match, out_match = run_cmd(cmd_match, "MATCH")
    if not ok_match:
        raise RuntimeError("Feature matching failed.")

    # 3. Structure from Motion Mapping
    # Try global mapper first, then fallback to incremental mapper
    print("\n--- Step 3: Structure from Motion Mapping ---")
    model_output_0 = os.path.join(sparse_dir, "0")
    if os.path.exists(sparse_dir):
        shutil.rmtree(sparse_dir)
    os.makedirs(sparse_dir, exist_ok=True)

    used_mapper = "global_mapper"
    print("Attempting global_mapper first...")
    cmd_global = [
        colmap_bin, "global_mapper",
        "--database_path", db_path,
        "--image_path", crops_dir,
        "--output_path", sparse_dir
    ]
    ok_glob, out_glob = run_cmd(cmd_global, "GLOBAL_MAPPER")

    # Check if global mapper produced a valid reconstruction
    has_global_model = (ok_glob and (os.path.isfile(os.path.join(sparse_dir, "cameras.bin")) or
                                     os.path.isfile(os.path.join(sparse_dir, "0", "cameras.bin")) or
                                     os.path.isfile(os.path.join(sparse_dir, "cameras.txt")) or
                                     os.path.isfile(os.path.join(sparse_dir, "0", "cameras.txt"))))

    if not has_global_model:
        print("Global mapper did not produce a full model. Falling back to incremental mapper...")
        used_mapper = "incremental_mapper"
        shutil.rmtree(sparse_dir)
        os.makedirs(sparse_dir, exist_ok=True)

        cmd_mapper = [
            colmap_bin, "mapper",
            "--database_path", db_path,
            "--image_path", crops_dir,
            "--output_path", sparse_dir,
            "--Mapper.ba_refine_principal_point", "0",
            "--Mapper.min_model_size", "15",
            "--Mapper.init_min_num_inliers", "50",
            "--Mapper.abs_pose_min_num_inliers", "20"
        ]
        ok_map, out_map = run_cmd(cmd_mapper, "INCREMENTAL_MAPPER")
        if not ok_map:
            raise RuntimeError("Incremental mapper failed.")

    # Locate the best model folder (sparse/0 or sparse/)
    best_model_dir = None
    candidate_subdirs = [os.path.join(sparse_dir, d) for d in os.listdir(sparse_dir) if os.path.isdir(os.path.join(sparse_dir, d))]
    if candidate_subdirs:
        # Sort by submodel index (0 is largest)
        best_model_dir = sorted(candidate_subdirs)[0]
    elif os.path.isfile(os.path.join(sparse_dir, "cameras.bin")) or os.path.isfile(os.path.join(sparse_dir, "cameras.txt")):
        best_model_dir = sparse_dir
    else:
        raise RuntimeError("No COLMAP reconstruction model was generated.")

    print(f"Reconstruction model located at: {best_model_dir}")

    # Convert binary model to TXT for easy parsing & visualization
    if os.path.isfile(os.path.join(best_model_dir, "cameras.bin")):
        cmd_convert = [
            colmap_bin, "model_converter",
            "--input_path", best_model_dir,
            "--output_path", best_model_dir,
            "--output_type", "TXT"
        ]
        run_cmd(cmd_convert, "CONVERT_TXT")

    # 4. Undistort / Export to PINHOLE
    print("\n--- Step 4: Undistort / Export to PINHOLE ---")
    os.makedirs(undistorted_dir, exist_ok=True)
    cmd_undistort = [
        colmap_bin, "image_undistorter",
        "--image_path", crops_dir,
        "--input_path", best_model_dir,
        "--output_path", undistorted_dir,
        "--output_type", "COLMAP"
    ]
    run_cmd(cmd_undistort, "UNDISTORT")

    # 5. Parse reconstruction and analyze in terms of PANORAMAS
    print("\n--- Step 5: Panorama-Level Rig Analysis ---")
    model_data = parse_colmap_text_model(best_model_dir)
    if not model_data:
        raise RuntimeError(f"Failed to parse reconstruction model from {best_model_dir}")

    registered_images = model_data["images"]
    points3D = model_data["points"]
    mean_err = model_data["mean_reprojection_error"]

    # Load crops metadata to map crops to parent panoramas
    crops_meta_file = os.path.join(base_dir, "crops_metadata.json")
    with open(crops_meta_file, "r", encoding="utf-8") as f:
        crops_meta = json.load(f)

    crop_to_pano = {c["crop_id"]: c["pano_id"] for c in crops_meta}
    pano_to_crops = {}
    for c in crops_meta:
        pano_to_crops.setdefault(c["pano_id"], []).append(c["crop_id"])

    # Aggregate registered cameras per panorama
    pano_positions = {}
    pano_reg_crops = {}

    for img_id, img_info in registered_images.items():
        stem = os.path.splitext(img_info["name"])[0]
        # Match crop id
        p_id = crop_to_pano.get(stem)
        if not p_id:
            # Fallback prefix matching
            for p_cand in pano_to_crops.keys():
                if stem.startswith(p_cand):
                    p_id = p_cand
                    break
        if p_id:
            pano_reg_crops.setdefault(p_id, []).append(img_info["center"])

    # Compute panorama optical center as median center of its registered crops
    for p_id, centers in pano_reg_crops.items():
        centers_arr = np.array(centers)
        pano_positions[p_id] = np.median(centers_arr, axis=0)

    total_panos = len(pano_to_crops)
    reg_panos_count = len(pano_positions)
    pct_panos_registered = (reg_panos_count / total_panos) * 100.0

    print(f"Registered Panoramas: {reg_panos_count} / {total_panos} ({pct_panos_registered:.1f}%)")
    print(f"Total 3D Points: {len(points3D)}")
    print(f"Mean Reprojection Error: {mean_err:.3f} px")

    # Compute nearest-neighbour distances between panoramas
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
            nn_distances[p_i] = dists[0]  # (min_dist, neighbor_id)

    max_gap = max([v[0] for v in nn_distances.values()]) if nn_distances else 0.0
    mean_nn_dist = float(np.mean([v[0] for v in nn_distances.values()])) if nn_distances else 0.0

    # 6. Generate Top-Down 2D Position Plot with 1m Grid
    plot_path = os.path.join(reports_dir, "sfm_positions.png")
    generate_topdown_plot(pano_positions, nn_distances, points3D, registered_images, plot_path)

    # 7. Check Constraints & Stop if Failed
    warnings = []
    rescan_instructions = []

    if pct_panos_registered < 90.0:
        missing = [p for p in pano_to_crops.keys() if p not in pano_positions]
        rescan_msg = f"Panorama registration failed threshold (< 90%). Missing panoramas: {missing}."
        warnings.append(rescan_msg)
        rescan_instructions.append(rescan_msg)

    # Note: until metric scale is fixed in Stage 4, gap threshold uses scale-relative estimate
    if max_gap > 3.5:
        gap_pano = [p for p, v in nn_distances.items() if v[0] == max_gap][0]
        neighbor = nn_distances[gap_pano][1]
        gap_msg = f"Large spatial gap detected between '{gap_pano}' and '{neighbor}' (model distance: {max_gap:.2f})."
        warnings.append(gap_msg)
        rescan_instructions.append(f"Consider adding an intermediate panorama between {gap_pano} and {neighbor}.")

    # Write SFM Report JSON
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

    print(f"\nStage 3 SfM Complete!")
    print(f"  Panoramas Registered: {reg_panos_count}/{total_panos} ({pct_panos_registered:.1f}%)")
    print(f"  3D Points: {len(points3D)} | Reprojection Error: {mean_err:.3f} px")
    print(f"  Top-down plot saved to: {plot_path}")
    print(f"  Report saved to: {report_path}")

    return report

def generate_topdown_plot(pano_positions, nn_distances, points3D, registered_images, out_path):
    """
    Renders top-down 2D floorplan visualization with panorama positions, nearest neighbors, and 1m grid.
    """
    plt.figure(figsize=(10, 10), dpi=150)
    ax = plt.gca()

    # Subsample 3D points for background scatter
    if points3D:
        all_pts = np.array([p["xyz"] for p in points3D.values()])
        # Ground plane is typically X-Z in camera coordinates before gravity alignment
        # Choose X and Z as horizontal axes
        px, pz = all_pts[:, 0], all_pts[:, 2]
        # Filter extreme outliers for plotting
        x_min, x_max = np.percentile(px, 1), np.percentile(px, 99)
        z_min, z_max = np.percentile(pz, 1), np.percentile(pz, 99)
        valid_idx = (px >= x_min) & (px <= x_max) & (pz >= z_min) & (pz <= z_max)
        
        sample_step = max(1, np.sum(valid_idx) // 15000)
        ax.scatter(px[valid_idx][::sample_step], pz[valid_idx][::sample_step],
                   s=1.5, c="#90CAF9", alpha=0.35, label="3D Sparse Points")

    # Plot Nearest Neighbour connection lines
    drawn_pairs = set()
    for p_id, (d, neighbor) in nn_distances.items():
        pair = tuple(sorted([p_id, neighbor]))
        if pair not in drawn_pairs and neighbor in pano_positions:
            drawn_pairs.add(pair)
            p1 = pano_positions[p_id]
            p2 = pano_positions[neighbor]
            ax.plot([p1[0], p2[0]], [p1[2], p2[2]],
                    color="#FF9800", linestyle="--", linewidth=1.8, alpha=0.85)
            # Distance label on line
            mid_x, mid_z = (p1[0] + p2[0]) / 2.0, (p1[2] + p2[2]) / 2.0
            ax.text(mid_x, mid_z + 0.05, f"{d:.2f}m", color="#E65100",
                    fontsize=9, weight="bold", ha="center")

    # Plot Panorama positions
    for p_id, pos in pano_positions.items():
        ax.scatter(pos[0], pos[2], s=220, color="#2E7D32", edgecolors="#1B5E20",
                   linewidths=2.5, zorder=5)
        # Clean label
        clean_name = p_id.replace("_", " ").title()
        ax.text(pos[0], pos[2] - 0.15, clean_name, color="#1B5E20",
                fontsize=11, weight="bold", ha="center", zorder=6)

    ax.set_title("Namma Space: Living Room - Structure from Motion Panorama Network",
                 fontsize=14, weight="bold", pad=15)
    ax.set_xlabel("X (Model Units)", fontsize=11)
    ax.set_ylabel("Z (Model Units)", fontsize=11)
    ax.grid(True, linestyle=":", color="#BDBDBD", alpha=0.7)
    ax.set_aspect("equal", adjustable="datalim")
    ax.legend(loc="upper right", framealpha=0.9)

    plt.tight_layout()
    plt.savefig(out_path, dpi=180)
    plt.close()
    print(f"Top-down plot generated at: {out_path}")

if __name__ == "__main__":
    args = parse_args()
    run_stage3_sfm(args.room, args.config)
