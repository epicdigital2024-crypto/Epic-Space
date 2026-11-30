#!/usr/bin/env python3
"""
Extract clean rectilinear perspective crops from calibrated Kitchen & Bedroom
360 equirectangular panoramas for phototexturing 3D surfaces in living_model.glb.
"""

import math
from pathlib import Path
import cv2
import numpy as np


def extract_pinhole_crop(
    pano_bgr: np.ndarray,
    u_frac: float,
    pitch_deg: float = 0.0,
    hfov_deg: float = 65.0,
    out_w: int = 512,
    out_h: int = 512,
) -> np.ndarray:
    H, W = pano_bgr.shape[:2]
    # Convention from equirectangular check: u=0.5 is looking at center heading;
    # increasing u sweeps clockwise in azimuth theta = (u - 0.5) * 2*pi
    yaw = (u_frac - 0.5) * 2.0 * math.pi
    pitch = math.radians(pitch_deg)

    # Pinhole camera basis vectors in equirect frame (+Z_cam = forward, +X_cam = right, +Y_cam = down)
    f = (out_w * 0.5) / math.tan(math.radians(hfov_deg) * 0.5)
    xs = (np.arange(out_w, dtype=np.float32) - (out_w - 1) * 0.5) / f
    ys = ((out_h - 1) * 0.5 - np.arange(out_h, dtype=np.float32)) / f
    gx, gy = np.meshgrid(xs, ys)
    gz = np.ones_like(gx)

    # Rotate ray by pitch around X then yaw around Y (y is up)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cy, sy = math.cos(yaw), math.sin(yaw)

    ry = gy * cp + gz * sp
    rz1 = -gy * sp + gz * cp
    rx1 = gx

    rx = rx1 * cy + rz1 * sy
    rz = -rx1 * sy + rz1 * cy

    norm = np.sqrt(rx * rx + ry * ry + rz * rz)
    lon = np.arctan2(rx, rz)  # [-pi, pi], 0 at center u=0.5
    lat = np.arcsin(np.clip(ry / norm, -1.0, 1.0))

    map_x = ((lon / (2.0 * math.pi) + 0.5) * W) % W
    map_y = np.clip((0.5 - lat / math.pi) * H, 0, H - 1)

    return cv2.remap(
        pano_bgr,
        map_x.astype(np.float32),
        map_y.astype(np.float32),
        interpolation=cv2.INTER_AREA,
        borderMode=cv2.BORDER_WRAP,
    )


def main():
    tex_dir = Path("scene/textures")
    tex_dir.mkdir(parents=True, exist_ok=True)

    specs = [
        # (source pano, u_frac, pitch_deg, hfov_deg, out_w, out_h, output filename)
        ("data/raw/kitchen/pano/centre.jpg",     0.265, -12.0, 26.0, 512, 320, "kitchen_backsplash_tile.jpg"),
        ("data/raw/kitchen/pano/centre.jpg",     0.250,  45.0, 14.0, 512, 256, "kitchen_oak_wood.jpg"),
        ("data/raw/kitchen/pano/cooktop.jpg",    0.680,   4.0, 26.0, 384, 320, "kitchen_cooktop_hood.jpg"),
        ("data/raw/kitchen/pano/cooktop.jpg",    0.692, -35.5, 22.0, 384, 256, "kitchen_gas_hob.jpg"),
        ("data/raw/kitchen/pano/cooktop.jpg",    0.492,  -4.0, 34.0, 384, 512, "kitchen_utility_balcony.jpg"),
        ("data/raw/kitchen/pano/centre.jpg",     0.870,   0.0, 22.0, 256, 320, "kitchen_purifier.jpg"),
        ("data/raw/kitchen/pano/appliance.jpg",  0.855,  -5.0, 36.0, 384, 448, "kitchen_oven_unit.jpg"),
        ("data/raw/kitchen/pano/appliance.jpg",  0.736,  -5.5, 26.0, 384, 288, "kitchen_microwave.jpg"),
        ("data/raw/kitchen/pano/centre.jpg",     0.544,  -8.5, 23.0, 320, 512, "kitchen_fridge.jpg"),
        ("data/raw/kitchen/pano/centre.jpg",     0.725,   2.0, 36.0, 512, 384, "kitchen_blind_counter.jpg"),
        ("data/raw/bedroom/pano/corridor.jpg",   0.335,   5.0, 54.0, 512, 384, "bedroom_corridor_db.jpg"),
        ("data/raw/bedroom/pano/corridor.jpg",   0.665,  -8.0, 40.0, 384, 512, "bedroom_bath_door.jpg"),
        ("data/raw/bedroom/pano/centre.jpg",     0.120,  -4.0, 72.0, 512, 512, "bedroom_wardrobe.jpg"),
        ("data/raw/bedroom/pano/bed.jpg",        0.035,  -2.0, 62.0, 512, 512, "bedroom_window_ac.jpg"),
        ("data/raw/bedroom/pano/bed.jpg",        0.240, -10.0, 72.0, 512, 512, "bedroom_headboard_bed.jpg"),
        ("data/raw/bedroom/pano/bed.jpg",        0.200, -56.0, 48.0, 512, 512, "bedroom_bedsheet.jpg"),
        ("data/raw/bedroom/pano/bed.jpg",        0.470,  -6.0, 58.0, 512, 512, "bedroom_study_desk.jpg"),
        ("data/raw/bedroom/pano/centre.jpg",     0.650, -60.0, 22.0, 512, 512, "bedroom_wood_floor.jpg"),
    ]

    cache = {}
    crops = []
    for pano_rel, u_frac, pitch, hfov, ow, oh, out_name in specs:
        if pano_rel not in cache:
            img = cv2.imread(pano_rel)
            if img is None:
                raise FileNotFoundError(f"Missing pano {pano_rel}")
            cache[pano_rel] = img
        crop = extract_pinhole_crop(cache[pano_rel], u_frac, pitch, hfov, ow, oh)
        out_path = tex_dir / out_name
        cv2.imwrite(str(out_path), crop, [int(cv2.IMWRITE_JPEG_QUALITY), 84])
        crops.append((out_name, crop))
        print(f"Extracted {out_name} ({ow}x{oh})")

    # Build a diagnostic 4x5 contact sheet in scratch/ for visual verification
    cols, rows = 4, 5
    tw, th = 220, 220
    sheet = np.zeros((rows * th, cols * tw, 3), dtype=np.uint8)
    for idx, (name, crop) in enumerate(crops):
        r, c = divmod(idx, cols)
        tile = cv2.resize(crop, (tw, th))
        cv2.putText(tile, name.replace(".jpg", "")[:22], (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1, cv2.LINE_AA)
        sheet[r * th : (r + 1) * th, c * tw : (c + 1) * tw] = tile
    Path("scratch").mkdir(exist_ok=True)
    cv2.imwrite("scratch/multiroom_textures_check.jpg", sheet, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
    print("Saved scratch/multiroom_textures_check.jpg")


if __name__ == "__main__":
    main()
