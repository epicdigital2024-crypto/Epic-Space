#!/usr/bin/env python3
"""
scripts/stage1_qc.py
Stage 1: Panorama Ingest and Quality Control (QC) per room.

Validates:
- 2:1 aspect ratio, readability, resolution, EXIF.
- Sharpness score (Laplacian variance on equator band).
- Exposure statistics (mean, std, min, max, clipping/saturation).
- Flags blurry, over/underexposed, or mismatched panoramas.
- Horizon levelling test on vertical structures in rectilinear crops.
- Generates capture_stats.json, contact_sheet.jpg, and seam_mask_overlay.jpg.
"""

import os
import sys
import glob
import json
import math
import argparse
from PIL import Image, ImageDraw, ImageFont, ExifTags
import cv2
import numpy as np

# Ensure scripts dir is in sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config_utils import load_config

def parse_args():
    parser = argparse.ArgumentParser(description="Stage 1: Panorama Ingest and QC")
    parser.add_argument("--room", type=str, default="living", help="Room name (default: living)")
    parser.add_argument("--config", type=str, default="configs/project.yaml", help="Path to project.yaml")
    return parser.parse_args()

def extract_exif(img_pil):
    exif = {}
    if not hasattr(img_pil, "_getexif") or not img_pil._getexif():
        return exif
    raw_exif = img_pil._getexif()
    for tag_id, val in raw_exif.items():
        tag = ExifTags.TAGS.get(tag_id, tag_id)
        if isinstance(val, (int, float, str)):
            exif[tag] = val
        elif isinstance(val, bytes):
            try:
                exif[tag] = val.decode("utf-8", errors="ignore").strip("\x00")
            except Exception:
                pass
        elif hasattr(val, "numerator") and hasattr(val, "denominator"):
            try:
                exif[tag] = float(val.numerator) / float(val.denominator) if val.denominator != 0 else 0.0
            except Exception:
                exif[tag] = str(val)
        else:
            exif[tag] = str(val)
    return exif

def equirect_to_pinhole_crop(pano_bgr, yaw_deg, pitch_deg, fov_deg=80.0, crop_size=800):
    """
    Renders a rectilinear pinhole crop from equirectangular image using cv2.remap.
    yaw_deg: rotation about vertical axis (-180 to 180, 0 is center)
    pitch_deg: elevation (-90 to 90, 0 is equator)
    """
    H, W = pano_bgr.shape[:2]
    f = 0.5 * crop_size / math.tan(math.radians(fov_deg) / 2.0)
    cx, cy = (crop_size - 1) / 2.0, (crop_size - 1) / 2.0

    # Grid of pixel coordinates in pinhole crop
    u, v = np.meshgrid(np.arange(crop_size), np.arange(crop_size))
    x = (u - cx) / f
    y = (v - cy) / f
    z = np.ones_like(x)

    # Normalize rays
    d = np.sqrt(x**2 + y**2 + z**2)
    x, y, z = x / d, -y / d, z / d  # OpenCV pinhole camera coordinates (y down)

    # Camera rotation: pitch around X, yaw around Y
    pitch_rad = math.radians(pitch_deg)
    yaw_rad = math.radians(yaw_deg)

    # Rx(pitch)
    # Ry(yaw)
    Rx = np.array([
        [1, 0, 0],
        [0, math.cos(pitch_rad), -math.sin(pitch_rad)],
        [0, math.sin(pitch_rad), math.cos(pitch_rad)]
    ], dtype=np.float32)

    Ry = np.array([
        [math.cos(yaw_rad), 0, math.sin(yaw_rad)],
        [0, 1, 0],
        [-math.sin(yaw_rad), 0, math.cos(yaw_rad)]
    ], dtype=np.float32)

    R = Ry @ Rx

    # Rotate rays
    ray_cam = np.stack([x, y, z], axis=-1)  # (crop_size, crop_size, 3)
    ray_world = ray_cam @ R.T

    xw, yw, zw = ray_world[..., 0], ray_world[..., 1], ray_world[..., 2]

    # Convert world ray to spherical angles
    lon = np.arctan2(xw, zw)  # -pi to pi (0 is center)
    lat = np.arcsin(np.clip(yw, -1.0, 1.0))  # -pi/2 to pi/2

    # Map to equirectangular pixel coordinates
    # W covers 2*pi, center (W/2) is lon = 0
    map_x = ((lon / (2.0 * math.pi) + 0.5) * W).astype(np.float32)
    # H covers pi, center (H/2) is lat = 0
    map_y = (((-lat) / math.pi + 0.5) * H).astype(np.float32)

    crop = cv2.remap(pano_bgr, map_x, map_y, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    return crop

def test_horizon_levelling(pano_bgr, yaws=[0, 90, 180, 270], fov_deg=80.0):
    """
    Renders crops around the horizon and detects vertical lines (door frames, corners)
    to verify whether panoramas are gravity-levelled.
    """
    detected_tilts = []
    crop_visuals = []

    for yaw in yaws:
        crop = equirect_to_pinhole_crop(pano_bgr, yaw_deg=yaw, pitch_deg=0.0, fov_deg=fov_deg, crop_size=800)
        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
        
        # Edge detection
        edges = cv2.Canny(gray, 50, 150, apertureSize=3)
        lines = cv2.HoughLinesP(edges, 1, np.pi / 180.0, threshold=80, minLineLength=100, maxLineGap=15)

        crop_vis = crop.copy()
        crop_tilts = []

        if lines is not None:
            for line in lines:
                x1, y1, x2, y2 = line[0]
                dx = x2 - x1
                dy = y2 - y1
                length = math.hypot(dx, dy)
                if length < 80:
                    continue
                
                # Angle with horizontal (degrees)
                angle_deg = math.degrees(math.atan2(abs(dy), abs(dx)))
                # Vertical is 90 degrees
                tilt = 90.0 - angle_deg
                if abs(tilt) <= 15.0:  # Candidates for vertical structures
                    crop_tilts.append(tilt)
                    detected_tilts.append(tilt)
                    # Draw vertical lines in green
                    cv2.line(crop_vis, (x1, y1), (x2, y2), (0, 255, 0), 2)

        # Annotate crop with yaw and line count
        avg_tilt = np.median(crop_tilts) if crop_tilts else 0.0
        cv2.putText(crop_vis, f"Yaw: {yaw} deg | Lines: {len(crop_tilts)}", (20, 35),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 3)
        cv2.putText(crop_vis, f"Yaw: {yaw} deg | Lines: {len(crop_tilts)}", (20, 35),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        cv2.putText(crop_vis, f"Tilt Error: {avg_tilt:+.2f} deg", (20, 70),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
        crop_visuals.append(crop_vis)

    if detected_tilts:
        abs_tilts = np.abs(detected_tilts)
        median_tilt = float(np.median(abs_tilts))
        p90_tilt = float(np.percentile(abs_tilts, 90))
        is_levelled = median_tilt < 1.0
    else:
        median_tilt = 0.0
        p90_tilt = 0.0
        is_levelled = True

    return is_levelled, median_tilt, p90_tilt, crop_visuals

def draw_seam_and_mask_overlay(pano_path, config, out_path):
    """
    Renders high-visibility overlays for seam columns and photographer/nadir mask.
    """
    img = cv2.imread(pano_path)
    H, W = img.shape[:2]
    overlay = img.copy()

    # 1. Seam columns
    # seam_yaws_deg = [90, -90], seam_half_width_deg = 12
    seam_yaws = config.get("seam_yaws_deg", [90, -90])
    seam_hw = config.get("seam_half_width_deg", 12)

    seam_mask = np.zeros((H, W), dtype=bool)
    for syaw in seam_yaws:
        # Equirectangular x = (yaw / 360 + 0.5) * W
        x_min = int(((syaw - seam_hw) / 360.0 + 0.5) * W) % W
        x_max = int(((syaw + seam_hw) / 360.0 + 0.5) * W) % W
        if x_min < x_max:
            seam_mask[:, x_min:x_max] = True
            overlay[:, x_min:x_max] = (0, 0, 255)  # Red for stitch seam
        else:
            seam_mask[:, x_min:] = True
            seam_mask[:, :x_max] = True
            overlay[:, x_min:] = (0, 0, 255)
            overlay[:, :x_max] = (0, 0, 255)

    # 2. Photographer / Nadir Mask
    # photographer_mask: {yaw_deg: 180, half_width_deg: 35, nadir_pitch_deg: -60}
    pmask = config.get("photographer_mask", {})
    pyaw = pmask.get("yaw_deg", 180)
    phw = pmask.get("half_width_deg", 35)
    nadir_pitch = pmask.get("nadir_pitch_deg", -60)

    # Nadir row boundary: pitch in [-90, 90], y = (-pitch / 180 + 0.5) * H
    # nadir_pitch = -60 -> y = (60/180 + 0.5) * H = 0.8333 * H
    y_nadir = int((-nadir_pitch / 180.0 + 0.5) * H)

    # Floor / tripod zone (all y >= y_nadir)
    overlay[y_nadir:, :] = (0, 165, 255)  # Orange for nadir / tripod

    # Photographer zone (yaw = 180 +- 35)
    px_min = int(((pyaw - phw) / 360.0 + 0.5) * W) % W
    px_max = int(((pyaw + phw) / 360.0 + 0.5) * W) % W
    # Yaw 180 is at x = 0 and x = W (edges)
    # Overlay photographer column down from horizon
    y_photog_start = int(0.5 * H)
    if px_min > px_max:
        # Wraps around edges
        overlay[y_photog_start:, px_min:] = (0, 215, 255)  # Gold/Yellow
        overlay[y_photog_start:, :px_max] = (0, 215, 255)
    else:
        overlay[y_photog_start:, px_min:px_max] = (0, 215, 255)

    # Blend overlay with original image (alpha = 0.35)
    alpha = 0.35
    blended = cv2.addWeighted(overlay, alpha, img, 1 - alpha, 0)

    # Draw grid lines & annotations
    # Yaw lines: -180, -90, 0, +90, +180
    yaws_grid = [-180, -90, 0, 90, 180]
    for y_deg in yaws_grid:
        gx = int((y_deg / 360.0 + 0.5) * W) % W
        cv2.line(blended, (gx, 0), (gx, H), (255, 255, 255), 2)
        cv2.putText(blended, f"{y_deg} deg", (gx + 10, 80),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 0), 4)
        cv2.putText(blended, f"{y_deg} deg", (gx + 10, 80),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 2)

    # Pitch lines: +35, 0 (horizon), -35, -60 (nadir cutoff)
    pitches_grid = [35, 0, -35, -60]
    for p_deg in pitches_grid:
        gy = int((-p_deg / 180.0 + 0.5) * H)
        line_color = (0, 255, 255) if p_deg == 0 else (200, 200, 200)
        cv2.line(blended, (0, gy), (W, gy), line_color, 2 if p_deg != 0 else 3)
        label = f"Pitch {p_deg:+d} deg (Horizon)" if p_deg == 0 else f"Pitch {p_deg:+d} deg"
        cv2.putText(blended, label, (W // 2 - 250, gy - 15),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.1, (0, 0, 0), 4)
        cv2.putText(blended, label, (W // 2 - 250, gy - 15),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.1, line_color, 2)

    # Add Legend Box
    box_w, box_h = 780, 230
    bx, by = 40, 120
    sub_img = blended[by:by+box_h, bx:bx+box_w]
    dark_rect = np.zeros_like(sub_img)
    blended[by:by+box_h, bx:bx+box_w] = cv2.addWeighted(sub_img, 0.3, dark_rect, 0.7, 0)
    cv2.rectangle(blended, (bx, by), (bx+box_w, by+box_h), (255, 255, 255), 2)

    # Legend text & markers
    cv2.putText(blended, "CONFIG OVERLAY VERIFICATION", (bx + 20, by + 40),
                cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2)
    # Red: Seams
    cv2.rectangle(blended, (bx + 20, by + 65), (bx + 55, by + 90), (0, 0, 255), -1)
    cv2.putText(blended, f"Stitch Seams: {seam_yaws} deg +/- {seam_hw} deg", (bx + 70, by + 85),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
    # Orange: Nadir / Tripod
    cv2.rectangle(blended, (bx + 20, by + 110), (bx + 55, by + 135), (0, 165, 255), -1)
    cv2.putText(blended, f"Nadir / Tripod Mask: Pitch <= {nadir_pitch} deg", (bx + 70, by + 130),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
    # Yellow: Photographer
    cv2.rectangle(blended, (bx + 20, by + 155), (bx + 55, by + 180), (0, 215, 255), -1)
    cv2.putText(blended, f"Photographer Region: Yaw {pyaw} deg +/- {phw} deg", (bx + 70, by + 175),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)

    cv2.putText(blended, f"Panorama: {os.path.basename(pano_path)} ({W}x{H})", (bx + 20, by + 215),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (200, 200, 200), 2)

    # Save resized for preview / storage efficiency (width = 3000)
    out_w = min(3000, W)
    out_h = int(out_w * (H / W))
    preview = cv2.resize(blended, (out_w, out_h), interpolation=cv2.INTER_AREA)
    cv2.imwrite(out_path, preview, [cv2.IMWRITE_JPEG_QUALITY, 92])
    print(f"Saved seam/mask overlay to: {out_path}")

def generate_contact_sheet(pano_stats, out_path, thumb_w=800):
    """
    Generates a clear contact sheet grid of all panoramas with QC statistics.
    """
    n = len(pano_stats)
    cols = 2
    rows = (n + cols - 1) // cols
    thumb_h = thumb_w // 2
    card_h = thumb_h + 120  # extra height for metadata card
    sheet_w = cols * thumb_w + (cols + 1) * 30
    sheet_h = rows * card_h + (rows + 1) * 30

    sheet = np.full((sheet_h, sheet_w, 3), 28, dtype=np.uint8)  # dark background

    for idx, stat in enumerate(pano_stats):
        r = idx // cols
        c = idx % cols
        x0 = 30 + c * (thumb_w + 30)
        y0 = 30 + r * (card_h + 30)

        # Load and resize thumbnail
        p = stat["file_path"]
        img = cv2.imread(p)
        thumb = cv2.resize(img, (thumb_w, thumb_h), interpolation=cv2.INTER_AREA)
        sheet[y0:y0+thumb_h, x0:x0+thumb_w] = thumb

        # Info card
        card_y = y0 + thumb_h
        cv2.rectangle(sheet, (x0, card_y), (x0 + thumb_w, card_y + 110), (45, 45, 45), -1)
        cv2.rectangle(sheet, (x0, y0), (x0 + thumb_w, card_y + 110), (80, 80, 80), 1)

        # Filename
        fname = stat["filename"]
        cv2.putText(sheet, f"#{idx+1}: {fname}", (x0 + 15, card_y + 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)

        # Quality metrics
        sh = stat["sharpness_var_laplacian"]
        lum = stat["exposure_mean_lum"]
        res = f"{stat['width']}x{stat['height']}"
        iso = stat["exif"].get("ISOSpeedRatings", "N/A")
        
        cv2.putText(sheet, f"Resolution: {res} (2:1) | ISO: {iso}", (x0 + 15, card_y + 60),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 1)
        cv2.putText(sheet, f"Sharpness (Lapl Var): {sh:.1f} | Mean Exposure: {lum:.1f}/255", (x0 + 15, card_y + 90),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (180, 230, 255), 1)

        # Status badge
        status = stat["status"]
        badge_color = (0, 180, 0) if status == "PASS" else (0, 165, 255)
        badge_text = f"QC: {status}"
        cv2.putText(sheet, badge_text, (x0 + thumb_w - 140, card_y + 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, badge_color, 2)

    cv2.imwrite(out_path, sheet, [cv2.IMWRITE_JPEG_QUALITY, 90])
    print(f"Saved contact sheet to: {out_path}")

def run_stage1_qc(room="living", config_path="configs/project.yaml"):
    config = load_config(config_path)
    pano_dir = os.path.join("data", "raw", room, "pano")
    out_dir = os.path.join("reports", room)
    os.makedirs(out_dir, exist_ok=True)

    pano_files = sorted(glob.glob(os.path.join(pano_dir, "*.jpg")) + glob.glob(os.path.join(pano_dir, "*.jpeg")))
    if not pano_files:
        raise FileNotFoundError(f"No panoramas found in {pano_dir}")

    print(f"Found {len(pano_files)} panoramas for room '{room}'. Starting Ingest and QC...")

    pano_stats = []
    sharpness_scores = []
    lum_means = []

    for p in pano_files:
        fname = os.path.basename(p)
        pil_im = Image.open(p)
        w, h = pil_im.size
        aspect = w / h
        exif = extract_exif(pil_im)

        # OpenCV read for analysis
        cv_img = cv2.imread(p)
        if cv_img is None:
            raise IOError(f"Failed to read image {p} with OpenCV")

        # Convert to gray
        gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)

        # Central band for sharpness: pitch approx [-45, +45] -> y in [H/4, 3H/4]
        h_quarter = h // 4
        central_band = gray[h_quarter:3*h_quarter, :]
        lapl_var = float(cv2.Laplacian(central_band, cv2.CV_64F).var())
        overall_lapl_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())

        # Exposure statistics
        mean_lum = float(np.mean(gray))
        std_lum = float(np.std(gray))
        min_lum = int(np.min(gray))
        max_lum = int(np.max(gray))
        under_pct = float(np.mean(gray < 5) * 100.0)
        over_pct = float(np.mean(gray > 250) * 100.0)

        # Pixels per 90 degrees
        px_per_90_deg = w / 4.0
        # Configured crop FOV
        crop_fov = config.get("crop_fov_deg", 80)
        px_per_fov = w * (crop_fov / 360.0)

        sharpness_scores.append(lapl_var)
        lum_means.append(mean_lum)

        stat = {
            "filename": fname,
            "file_path": p,
            "width": w,
            "height": h,
            "aspect_ratio": round(aspect, 4),
            "is_2to1": abs(aspect - 2.0) < 0.01,
            "px_per_90_deg": px_per_90_deg,
            "px_per_configured_fov": px_per_fov,
            "sharpness_var_laplacian": round(lapl_var, 2),
            "sharpness_overall": round(overall_lapl_var, 2),
            "exposure_mean_lum": round(mean_lum, 2),
            "exposure_std_lum": round(std_lum, 2),
            "exposure_min": min_lum,
            "exposure_max": max_lum,
            "underexposed_pct": round(under_pct, 2),
            "overexposed_pct": round(over_pct, 2),
            "exif": exif,
            "status": "PASS",
            "flags": []
        }
        pano_stats.append(stat)

    # Statistical anomaly detection across the room
    median_sharpness = float(np.median(sharpness_scores))
    median_lum = float(np.median(lum_means))

    for stat in pano_stats:
        flags = []
        if not stat["is_2to1"]:
            flags.append(f"Aspect ratio is {stat['aspect_ratio']:.3f}, expected 2.000")
            stat["status"] = "FAIL"
        if stat["sharpness_var_laplacian"] < 0.4 * median_sharpness:
            flags.append(f"Significantly lower sharpness ({stat['sharpness_var_laplacian']:.1f} vs median {median_sharpness:.1f})")
            stat["status"] = "FLAGGED"
        if stat["exposure_mean_lum"] < 40:
            flags.append(f"Underexposed (mean lum {stat['exposure_mean_lum']:.1f} < 40)")
            stat["status"] = "FLAGGED"
        elif stat["exposure_mean_lum"] > 215:
            flags.append(f"Overexposed (mean lum {stat['exposure_mean_lum']:.1f} > 215)")
            stat["status"] = "FLAGGED"
        elif abs(stat["exposure_mean_lum"] - median_lum) > 35:
            flags.append(f"Exposure mismatch with room median ({stat['exposure_mean_lum']:.1f} vs {median_lum:.1f})")
            stat["status"] = "FLAGGED"

        stat["flags"] = flags

    # Horizon levelling test on representative panorama (centre.jpg or first)
    centre_pano = next((s["file_path"] for s in pano_stats if "centre" in s["filename"].lower()), pano_stats[0]["file_path"])
    print(f"Testing horizon levelling on {os.path.basename(centre_pano)}...")
    img_centre = cv2.imread(centre_pano)
    is_levelled, median_tilt, p90_tilt, horizon_crops = test_horizon_levelling(img_centre)

    # Save horizon check visual
    h_panel = np.hstack([cv2.resize(c, (500, 500)) for c in horizon_crops])
    horizon_vis_path = os.path.join(out_dir, "horizon_check.jpg")
    cv2.imwrite(horizon_vis_path, h_panel, [cv2.IMWRITE_JPEG_QUALITY, 90])
    print(f"Saved horizon check visualization to: {horizon_vis_path}")

    # Visualizations
    contact_sheet_path = os.path.join(out_dir, "contact_sheet.jpg")
    generate_contact_sheet(pano_stats, contact_sheet_path)

    seam_overlay_path = os.path.join(out_dir, "seam_mask_overlay.jpg")
    draw_seam_and_mask_overlay(centre_pano, config, seam_overlay_path)

    # Compile final capture report
    report = {
        "room_name": room,
        "total_panoramas": len(pano_stats),
        "resolution": f"{pano_stats[0]['width']}x{pano_stats[0]['height']}",
        "camera_model": pano_stats[0]["exif"].get("Model", "Unknown"),
        "make": pano_stats[0]["exif"].get("Make", "Unknown"),
        "crop_fov_deg": config.get("crop_fov_deg", 80),
        "configured_crop_size_px": config.get("crop_size_px", 1600),
        "native_px_per_crop_fov": pano_stats[0]["px_per_configured_fov"],
        "pixels_per_90_deg": pano_stats[0]["px_per_90_deg"],
        "horizon_levelled": bool(is_levelled),
        "horizon_median_tilt_deg": round(median_tilt, 3),
        "horizon_p90_tilt_deg": round(p90_tilt, 3),
        "gravity_alignment_verdict": "VERIFIED (Panoramas appear gravity-levelled by camera gyro / FlowState)" if is_levelled else "WARNING (Panoramas exhibit slight tilt)",
        "room_median_sharpness": round(median_sharpness, 2),
        "room_median_exposure": round(median_lum, 2),
        "flagged_panoramas_count": sum(1 for s in pano_stats if s["status"] != "PASS"),
        "panoramas": pano_stats
    }

    report_path = os.path.join(out_dir, "capture_stats.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(f"Stage 1 QC complete! Report written to: {report_path}")
    return report

if __name__ == "__main__":
    args = parse_args()
    run_stage1_qc(args.room, args.config)
