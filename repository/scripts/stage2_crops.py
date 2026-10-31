#!/usr/bin/env python3
"""
scripts/stage2_crops.py
Stage 2: Equirectangular to Perspective Rig Crops.

- Cuts each equirectangular panorama into pinhole crops using configured yaw and pitch rows.
- Computes exact camera intrinsics (PINHOLE) and relative 3D rotations (quaternions & matrices).
- Generates binary masks (255 = valid, 0 = masked) for:
    - Nadir / monopod / tripod region (pitch <= -60 deg)
    - Photographer region (yaw 180 +/- 35 deg, pitch <= 0 deg)
    - Stitch seam regions (yaw +/- 90 +/- 12 deg)
- Memory-safe processing via cv2.remap.
- Filters and ranks crops by information content (Laplacian texture variance).
- Saves crops, masks (COLMAP & Nerfstudio compatible), rig_config.json, and preview grid.
"""

import os
import sys
import glob
import json
import math
import argparse
import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config_utils import load_config

def parse_args():
    parser = argparse.ArgumentParser(description="Stage 2: Equirectangular -> Perspective Crops")
    parser.add_argument("--room", type=str, default="living", help="Room name (default: living)")
    parser.add_argument("--config", type=str, default="configs/project.yaml", help="Path to project.yaml")
    return parser.parse_args()

def rotation_matrix_to_quaternion(R):
    """
    Converts 3x3 rotation matrix to quaternion [qw, qx, qy, qz].
    """
    tr = R[0, 0] + R[1, 1] + R[2, 2]
    if tr > 0:
        S = math.sqrt(tr + 1.0) * 2.0
        qw = 0.25 * S
        qx = (R[2, 1] - R[1, 2]) / S
        qy = (R[0, 2] - R[2, 0]) / S
        qz = (R[1, 0] - R[0, 1]) / S
    elif (R[0, 0] > R[1, 1]) and (R[0, 0] > R[2, 2]):
        S = math.sqrt(1.0 + R[0, 0] - R[1, 1] - R[2, 2]) * 2.0
        qw = (R[2, 1] - R[1, 2]) / S
        qx = 0.25 * S
        qy = (R[0, 1] + R[1, 0]) / S
        qz = (R[0, 2] + R[2, 0]) / S
    elif R[1, 1] > R[2, 2]:
        S = math.sqrt(1.0 + R[1, 1] - R[0, 0] - R[2, 2]) * 2.0
        qw = (R[0, 2] - R[2, 0]) / S
        qx = (R[0, 1] + R[1, 0]) / S
        qy = 0.25 * S
        qz = (R[1, 2] + R[2, 1]) / S
    else:
        S = math.sqrt(1.0 + R[2, 2] - R[0, 0] - R[1, 1]) * 2.0
        qw = (R[1, 0] - R[0, 1]) / S
        qx = (R[0, 2] + R[2, 0]) / S
        qy = (R[1, 2] + R[2, 1]) / S
        qz = 0.25 * S
    
    # Normalize
    norm = math.sqrt(qw*qw + qx*qx + qy*qy + qz*qz)
    return [qw / norm, qx / norm, qy / norm, qz / norm]

def precompute_crop_geometry(crop_size=1600, fov_deg=80.0):
    """
    Precomputes normalized camera ray grid for pinhole camera.
    """
    f = 0.5 * crop_size / math.tan(math.radians(fov_deg) / 2.0)
    cx = (crop_size - 1) / 2.0
    cy = (crop_size - 1) / 2.0

    u, v = np.meshgrid(np.arange(crop_size), np.arange(crop_size))
    x = (u - cx) / f
    y = (v - cy) / f
    z = np.ones_like(x)
    d = np.sqrt(x**2 + y**2 + z**2)
    x, y, z = x / d, -y / d, z / d  # OpenCV camera coords (y down, z forward)
    rays_cam = np.stack([x, y, z], axis=-1)

    return f, cx, cy, rays_cam

def compute_rig_rotation(yaw_deg, pitch_deg):
    """
    Computes camera rotation relative to panorama frame.
    Pitch around X axis, yaw around Y axis.
    Returns:
        R_cam_to_pano: 3x3 rotation matrix from camera frame to panorama frame
        R_pano_to_cam: 3x3 rotation matrix from panorama frame to camera frame
        q_cam_to_pano: [qw, qx, qy, qz]
        q_pano_to_cam: [qw, qx, qy, qz]
    """
    pitch_rad = math.radians(pitch_deg)
    yaw_rad = math.radians(yaw_deg)

    # Rx(pitch)
    Rx = np.array([
        [1.0, 0.0, 0.0],
        [0.0, math.cos(pitch_rad), -math.sin(pitch_rad)],
        [0.0, math.sin(pitch_rad), math.cos(pitch_rad)]
    ], dtype=np.float64)

    # Ry(yaw)
    Ry = np.array([
        [math.cos(yaw_rad), 0.0, math.sin(yaw_rad)],
        [0.0, 1.0, 0.0],
        [-math.sin(yaw_rad), 0.0, math.cos(yaw_rad)]
    ], dtype=np.float64)

    R_cam_to_pano = Ry @ Rx
    R_pano_to_cam = R_cam_to_pano.T

    q_cam_to_pano = rotation_matrix_to_quaternion(R_cam_to_pano)
    q_pano_to_cam = rotation_matrix_to_quaternion(R_pano_to_cam)

    return R_cam_to_pano, R_pano_to_cam, q_cam_to_pano, q_pano_to_cam

def generate_crop_and_mask(pano_img, rays_cam, R_cam_to_pano, W, H, config):
    """
    Remaps equirectangular image to rectilinear crop and computes binary mask.
    Mask: 255 = valid, 0 = masked (seam, nadir, photographer).
    """
    # Rotate rays to panorama spherical coordinates
    rays_world = rays_cam @ R_cam_to_pano.T
    xw, yw, zw = rays_world[..., 0], rays_world[..., 1], rays_world[..., 2]

    # Longitude (-pi to pi), Latitude (-pi/2 to pi/2)
    lon = np.arctan2(xw, zw)
    lat = np.arcsin(np.clip(yw, -1.0, 1.0))

    # Equirectangular pixel coordinates
    map_x = ((lon / (2.0 * math.pi) + 0.5) * W).astype(np.float32)
    map_y = (((-lat) / math.pi + 0.5) * H).astype(np.float32)

    # Remap image
    crop_bgr = cv2.remap(pano_img, map_x, map_y, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)

    # Compute binary mask
    lon_deg = np.degrees(lon)
    lat_deg = np.degrees(lat)

    # 1. Seams: seam_yaws_deg +/- seam_half_width_deg
    seam_yaws = config.get("seam_yaws_deg", [90, -90])
    seam_hw = config.get("seam_half_width_deg", 12)
    is_seam = np.zeros(lon_deg.shape, dtype=bool)
    for syaw in seam_yaws:
        low = syaw - seam_hw
        high = syaw + seam_hw
        is_seam |= ((lon_deg >= low) & (lon_deg <= high))

    # 2. Nadir / tripod: pitch <= nadir_pitch_deg
    pmask = config.get("photographer_mask", {})
    nadir_pitch = pmask.get("nadir_pitch_deg", -60)
    is_nadir = (lat_deg <= nadir_pitch)

    # 3. Photographer: yaw 180 +/- 35, pitch <= 0
    pyaw = pmask.get("yaw_deg", 180)
    phw = pmask.get("half_width_deg", 35)
    # Longitude near +/- 180
    is_photog_lon = (lon_deg >= (180.0 - phw)) | (lon_deg <= (-180.0 + phw))
    is_photog = is_photog_lon & (lat_deg <= 0.0)

    # Combined mask: 255 valid, 0 invalid
    mask = np.full(lon_deg.shape, 255, dtype=np.uint8)
    mask[is_seam | is_nadir | is_photog] = 0

    # Information score: Laplacian variance on valid unmasked pixels
    gray = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2GRAY)
    lapl = np.abs(cv2.Laplacian(gray, cv2.CV_64F))
    valid_pixels = (mask == 255)
    if np.sum(valid_pixels) > 1000:
        texture_score = float(np.var(lapl[valid_pixels]))
    else:
        texture_score = 0.0

    seam_fraction = float(np.mean(is_seam))
    masked_fraction = float(np.mean(mask == 0))

    return crop_bgr, mask, texture_score, seam_fraction, masked_fraction

def run_stage2_crops(room="living", config_path="configs/project.yaml"):
    config = load_config(config_path)

    crop_fov = config.get("crop_fov_deg", 80)
    crop_size = config.get("crop_size_px", 1600)
    yaw_list = config.get("yaw_list_deg", [0, 40, -40, 140, -140, 180])
    pitch_rows = config.get("pitch_rows_deg", [0, 35, -35])
    max_crops = config.get("max_crops_per_room", 600)

    pano_dir = os.path.join("data", "raw", room, "pano")
    out_base = os.path.join("data", "processed", room)
    crops_dir = os.path.join(out_base, "crops")
    masks_dir = os.path.join(out_base, "masks")
    reports_dir = os.path.join("reports", room)

    os.makedirs(crops_dir, exist_ok=True)
    os.makedirs(masks_dir, exist_ok=True)
    os.makedirs(reports_dir, exist_ok=True)

    pano_files = sorted(glob.glob(os.path.join(pano_dir, "*.jpg")) + glob.glob(os.path.join(pano_dir, "*.jpeg")))
    if not pano_files:
        raise FileNotFoundError(f"No panoramas found in {pano_dir}")

    print(f"Generating perspective crops for room '{room}':")
    print(f"  Panoramas: {len(pano_files)}")
    print(f"  Crop Size: {crop_size}x{crop_size} px | FOV: {crop_fov} deg")
    print(f"  Yaws ({len(yaw_list)}): {yaw_list} deg")
    print(f"  Pitch rows ({len(pitch_rows)}): {pitch_rows} deg")
    print(f"  Max crops per room: {max_crops}")

    # Precompute pinhole ray grid
    focal_len, cx, cy, rays_cam = precompute_crop_geometry(crop_size=crop_size, fov_deg=crop_fov)

    all_crops_meta = []
    skipped_seam_crops = []

    # First pass: generate all candidate crops
    for pano_idx, pano_path in enumerate(pano_files):
        pano_fname = os.path.basename(pano_path)
        pano_id = os.path.splitext(pano_fname)[0]
        print(f"Processing panorama [{pano_idx+1}/{len(pano_files)}]: {pano_fname}...")

        pano_img = cv2.imread(pano_path)
        H, W = pano_img.shape[:2]

        for p_deg in pitch_rows:
            for y_deg in yaw_list:
                crop_id = f"{pano_id}_yaw{y_deg:+04d}_pitch{p_deg:+03d}"
                
                # Compute exact rig rotations
                R_c2p, R_p2c, q_c2p, q_p2c = compute_rig_rotation(y_deg, p_deg)

                # Generate crop and mask
                crop_bgr, mask, texture_score, seam_pct, masked_pct = generate_crop_and_mask(
                    pano_img, rays_cam, R_c2p, W, H, config
                )

                # Skip rule: If center of crop directly targets stitch seam (e.g. seam_pct > 0.40)
                if seam_pct > 0.40:
                    skipped_seam_crops.append({
                        "crop_id": crop_id,
                        "pano_id": pano_id,
                        "yaw_deg": y_deg,
                        "pitch_deg": p_deg,
                        "reason": f"Seam overlap {seam_pct*100:.1f}% exceeds 40%"
                    })
                    continue

                meta = {
                    "crop_id": crop_id,
                    "pano_id": pano_id,
                    "pano_filename": pano_fname,
                    "yaw_deg": y_deg,
                    "pitch_deg": p_deg,
                    "fov_deg": crop_fov,
                    "width": crop_size,
                    "height": crop_size,
                    "focal_length": round(float(focal_len), 4),
                    "cx": round(float(cx), 4),
                    "cy": round(float(cy), 4),
                    "camera_model": "PINHOLE",
                    "R_cam_to_pano": R_c2p.tolist(),
                    "R_pano_to_cam": R_p2c.tolist(),
                    "q_cam_to_pano_wxyz": q_c2p,
                    "q_pano_to_cam_wxyz": q_p2c,
                    "translation_cam_to_pano": [0.0, 0.0, 0.0],
                    "texture_score": round(texture_score, 2),
                    "seam_overlap_pct": round(seam_pct * 100.0, 2),
                    "masked_pct": round(masked_pct * 100.0, 2),
                    "crop_bgr": crop_bgr,
                    "mask": mask
                }
                all_crops_meta.append(meta)

    # Sort and cap at max_crops_per_room if needed (dropping lowest texture score)
    total_candidates = len(all_crops_meta)
    if total_candidates > max_crops:
        print(f"Capping crops from {total_candidates} to max {max_crops} by texture informativeness...")
        all_crops_meta.sort(key=lambda m: m["texture_score"], reverse=True)
        selected_crops = all_crops_meta[:max_crops]
        dropped_crops = all_crops_meta[max_crops:]
    else:
        selected_crops = all_crops_meta
        dropped_crops = []

    print(f"Writing {len(selected_crops)} crops and masks to disk...")

    clean_meta_list = []
    sample_preview_items = []

    for idx, c in enumerate(selected_crops):
        crop_id = c["crop_id"]
        crop_filename = f"{crop_id}.jpg"
        crop_path = os.path.join(crops_dir, crop_filename)

        # Nerfstudio & COLMAP compatible mask naming:
        # masks/{crop_id}.png and masks/{crop_id}.jpg.png
        mask_filename = f"{crop_id}.png"
        mask_path = os.path.join(masks_dir, mask_filename)
        colmap_mask_path = os.path.join(masks_dir, f"{crop_filename}.png")

        # Save image and mask
        cv2.imwrite(crop_path, c["crop_bgr"], [cv2.IMWRITE_JPEG_QUALITY, 95])
        cv2.imwrite(mask_path, c["mask"])
        cv2.imwrite(colmap_mask_path, c["mask"])

        # Also store mask directly next to image as crop_id.jpg.png for COLMAP image-reader convenience
        colmap_same_dir_mask = os.path.join(crops_dir, f"{crop_filename}.png")
        cv2.imwrite(colmap_same_dir_mask, c["mask"])

        # Collect sample preview items for checkpoint
        if c["pano_id"] == "centre" or idx % (len(selected_crops) // 6 + 1) == 0:
            if len(sample_preview_items) < 6:
                sample_preview_items.append((c["crop_id"], c["crop_bgr"], c["mask"], c["texture_score"]))

        # Remove image arrays from metadata dict before JSON dump
        meta_entry = {k: v for k, v in c.items() if k not in ["crop_bgr", "mask"]}
        meta_entry["crop_image_file"] = os.path.relpath(crop_path, out_base)
        meta_entry["mask_file"] = os.path.relpath(mask_path, out_base)
        clean_meta_list.append(meta_entry)

    # Save crops metadata
    meta_path = os.path.join(out_base, "crops_metadata.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(clean_meta_list, f, indent=2)

    # Build COLMAP Rig Config JSON
    # Group virtual cameras by relative rotation
    rig_config = []
    # Identify unique camera poses in rig (yaw, pitch combinations)
    unique_rig_cams = {}
    cam_id_counter = 1
    for p_deg in pitch_rows:
        for y_deg in yaw_list:
            key = (y_deg, p_deg)
            R_c2p, R_p2c, q_c2p, q_p2c = compute_rig_rotation(y_deg, p_deg)
            unique_rig_cams[key] = {
                "camera_id": cam_id_counter,
                "prefix": f"yaw{y_deg:+04d}_pitch{p_deg:+03d}",
                "rel_tvec": [0.0, 0.0, 0.0],
                "rel_qvec": q_p2c,  # COLMAP stores world/rig-to-camera rotation [qw, qx, qy, qz]
                "intrinsics": [float(focal_len), float(focal_len), float(cx), float(cy)],
                "camera_model": "PINHOLE"
            }
            cam_id_counter += 1

    rig_config_entry = {
        "cameras": list(unique_rig_cams.values())
    }
    rig_config.append(rig_config_entry)

    rig_config_path = os.path.join(out_base, "rig_config.json")
    with open(rig_config_path, "w", encoding="utf-8") as f_rig:
        json.dump(rig_config, f_rig, indent=2)

    # Generate Preview Grid Artifact
    preview_path = os.path.join(reports_dir, "sample_crops_grid.jpg")
    generate_sample_crops_grid(sample_preview_items, preview_path)

    # Summary Report
    summary = {
        "room_name": room,
        "total_panoramas": len(pano_files),
        "total_crops_generated": len(selected_crops),
        "crops_per_panorama": len(selected_crops) // len(pano_files),
        "crop_size_px": crop_size,
        "crop_fov_deg": crop_fov,
        "focal_length_px": round(float(focal_len), 2),
        "principal_point": [round(float(cx), 1), round(float(cy), 1)],
        "camera_model": "PINHOLE",
        "skipped_seam_crops_count": len(skipped_seam_crops),
        "dropped_low_texture_crops": len(dropped_crops),
        "average_masked_pct": round(float(np.mean([m["masked_pct"] for m in clean_meta_list])), 2),
        "min_texture_score": round(float(np.min([m["texture_score"] for m in clean_meta_list])), 2),
        "max_texture_score": round(float(np.max([m["texture_score"] for m in clean_meta_list])), 2),
        "median_texture_score": round(float(np.median([m["texture_score"] for m in clean_meta_list])), 2),
        "rig_virtual_cameras_count": len(unique_rig_cams),
        "rig_config_file": os.path.relpath(rig_config_path, "."),
        "metadata_file": os.path.relpath(meta_path, ".")
    }

    summary_path = os.path.join(reports_dir, "crops_summary.json")
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print(f"\nStage 2 Complete!")
    print(f"  Generated: {len(selected_crops)} crops & masks ({summary['crops_per_panorama']} per panorama)")
    print(f"  Rig definition: {len(unique_rig_cams)} virtual cameras")
    print(f"  Summary saved to: {summary_path}")

    return summary

def generate_sample_crops_grid(sample_items, out_path, item_size=500):
    """
    Renders side-by-side (crop | masked overlay) grid for checkpoint verification.
    """
    n = len(sample_items)
    cols = 2
    rows = (n + cols - 1) // cols

    cell_w = item_size * 2 + 30  # crop + masked overlay
    cell_h = item_size + 60
    grid_w = cols * cell_w + 30
    grid_h = rows * cell_h + 30

    grid = np.full((grid_h, grid_w, 3), 32, dtype=np.uint8)

    for idx, (crop_id, crop_bgr, mask, tex) in enumerate(sample_items):
        r = idx // cols
        c = idx % cols
        x0 = 20 + c * cell_w
        y0 = 20 + r * cell_h

        # Resize crop
        small_crop = cv2.resize(crop_bgr, (item_size, item_size), interpolation=cv2.INTER_AREA)

        # Color-code mask overlay (red on masked pixels, if any)
        small_mask = cv2.resize(mask, (item_size, item_size), interpolation=cv2.INTER_NEAREST)
        mask_vis = small_crop.copy()
        masked_idx = (small_mask == 0)
        if np.any(masked_idx):
            red = np.array([0, 0, 220], dtype=np.float32)
            orig = mask_vis[masked_idx].astype(np.float32)
            blended = (0.35 * orig + 0.65 * red).clip(0, 255).astype(np.uint8)
            mask_vis[masked_idx] = blended

        # Place crop and masked preview side by side
        grid[y0:y0+item_size, x0:x0+item_size] = small_crop
        grid[y0:y0+item_size, x0+item_size+10:x0+2*item_size+10] = mask_vis

        # Label
        label = f"{crop_id} (Tex: {tex:.1f})"
        cv2.putText(grid, label, (x0, y0 + item_size + 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)

    cv2.imwrite(out_path, grid, [cv2.IMWRITE_JPEG_QUALITY, 90])
    print(f"Saved sample crops preview grid to: {out_path}")

if __name__ == "__main__":
    args = parse_args()
    run_stage2_crops(args.room, args.config)
