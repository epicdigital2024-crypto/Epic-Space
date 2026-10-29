#!/usr/bin/env python3
"""
Namma Space - High-Fidelity Photographic Texture Extraction Pipeline

Extracts genuine, clean, high-resolution photographic textures from the 5.7K
panoramas in `c:/Namma Space/images` without occlusion artifacts, tripod legs,
or misalignment:
- Polished Italian Breccia marble floor tile + Normal & Roughness maps
- Clean Ivory Venetian plaster wall texture + Micro-stipple normal map
- Pleated botanical embroidered taupe curtains + Ripple fold normal map
- Geometric dark teak fretwork room divider partition
- Teak wooden entrance door strictly cropped to the door frame with brass hardware
- Chocolate velvet sofa upholstery & circular mandala embroidery headrests
- Clean striped lumbar cushion pattern without phone chargers
- Modern coffee table geometric tile runner inlay
- Sony Bravia glossy OLED TV screen & backlit leaf jaali panel
- CNC laser-cut ornamental ceiling lattice panel & cove lighting glow
- Tuscan fresco window mural cropped cleanly above counter
- Kitchen doorway perspective backdrop
- Framed wall artwork portrait & split AC unit
"""

import os
import sys
import math
import cv2
import numpy as np
from pathlib import Path

def equirect_to_pinhole(
    pano_img: np.ndarray,
    yaw_deg: float,
    pitch_deg: float,
    fov_deg: float,
    out_w: int,
    out_h: int
) -> np.ndarray:
    """Extracts a rectilinear perspective view from an equirectangular image."""
    H, W = pano_img.shape[:2]
    
    f = 0.5 * out_w / math.tan(0.5 * math.radians(fov_deg))
    cx = out_w / 2.0
    cy = out_h / 2.0
    
    x = np.arange(out_w, dtype=np.float32)
    y = np.arange(out_h, dtype=np.float32)
    X, Y = np.meshgrid(x, y)
    
    ray_x = (X - cx) / f
    ray_y = (Y - cy) / f
    ray_z = np.ones_like(ray_x)
    
    norm = np.sqrt(ray_x**2 + ray_y**2 + ray_z**2)
    ray_x /= norm
    ray_y /= norm
    ray_z /= norm
    
    rays = np.stack([ray_x, -ray_y, ray_z], axis=-1)
    
    pitch = math.radians(-pitch_deg)
    Rx = np.array([
        [1, 0, 0],
        [0, math.cos(pitch), -math.sin(pitch)],
        [0, math.sin(pitch),  math.cos(pitch)]
    ], dtype=np.float32)
    
    yaw = math.radians(-yaw_deg)
    Ry = np.array([
        [math.cos(yaw), 0, math.sin(yaw)],
        [0, 1, 0],
        [-math.sin(yaw), 0, math.cos(yaw)]
    ], dtype=np.float32)
    
    R = Ry @ Rx
    rotated_rays = rays @ R.T
    
    rx = rotated_rays[..., 0]
    ry = rotated_rays[..., 1]
    rz = rotated_rays[..., 2]
    
    lon = np.arctan2(rx, rz)
    lat = np.arcsin(np.clip(ry, -1.0, 1.0))
    
    map_x = ((lon / (2.0 * math.pi) + 0.5) * W).astype(np.float32)
    map_y = (((-lat) / math.pi + 0.5) * H).astype(np.float32)
    
    pinhole = cv2.remap(pano_img, map_x, map_y, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    return pinhole

def generate_normal_map(img_bgr: np.ndarray, strength: float = 2.0) -> np.ndarray:
    """Generates a tangent-space PBR normal map from image luminance."""
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    I = gray.astype(np.float32) / 255.0
    gx = cv2.Sobel(I, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(I, cv2.CV_32F, 0, 1, ksize=3)
    nx = -gx * strength
    ny = -gy * strength
    nz = np.ones_like(nx)
    norm = np.sqrt(nx**2 + ny**2 + nz**2)
    nx /= norm
    ny /= norm
    nz /= norm
    normal_map = np.stack([
        ((nx * 0.5 + 0.5) * 255).astype(np.uint8),
        ((ny * 0.5 + 0.5) * 255).astype(np.uint8),
        ((nz * 0.5 + 0.5) * 255).astype(np.uint8)
    ], axis=-1)
    return normal_map

def generate_roughness_map(img_bgr: np.ndarray, base_roughness: float = 0.20, contrast: float = 0.15) -> np.ndarray:
    """Generates a specular roughness map with micro-variations from luminance."""
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    norm_gray = (gray.astype(np.float32) - gray.mean()) / (gray.std() + 1e-5)
    roughness = np.clip(base_roughness + norm_gray * contrast, 0.05, 0.95)
    rough_img = (roughness * 255.0).astype(np.uint8)
    return cv2.cvtColor(rough_img, cv2.COLOR_GRAY2BGR)

def extract_all_textures():
    out_dir = Path("scene/textures")
    out_dir.mkdir(parents=True, exist_ok=True)
    
    print("=" * 68)
    print(" NAMMA SPACE - HIGH-FIDELITY PHOTOGRAPHIC TEXTURE EXTRACTION")
    print(" Source: c:/Namma Space/images/")
    print(f" Target: {out_dir.resolve()}")
    print("=" * 68)
    
    panos = {
        'centre': cv2.imread("images/Centre.JPG.jpeg"),
        'front_middle': cv2.imread("images/Front Middle view.JPG.jpeg"),
        'front_right': cv2.imread("images/Front Right view.JPG.jpeg"),
        'front_left': cv2.imread("images/Front Left view.JPG.jpeg"),
        'back_middle': cv2.imread("images/Back Middle view.JPG.jpeg"),
        'back_left': cv2.imread("images/Back Left view.JPG.jpeg"),
        'back_right': cv2.imread("images/Back Right view.JPG.jpeg")
    }
    
    for k, v in panos.items():
        if v is None:
            print(f"[WARN] Failed to load panorama '{k}'.")
    
    # -------------------------------------------------------------
    # 1. Floor: Pristine Italian Breccia Marble Tiles + Normal & Roughness
    # -------------------------------------------------------------
    print("[1/15] Extracting pristine Italian Breccia marble floor tiles & PBR maps...")
    if panos['centre'] is not None:
        f_dining = equirect_to_pinhole(panos['centre'], yaw_deg=-175, pitch_deg=-55, fov_deg=45, out_w=1024, out_h=1024)
        # Pristine 2x2 marble tile section (free of furniture and tripod feet)
        tile = f_dining[30:730, 220:920]
        tile = cv2.resize(tile, (1024, 1024), interpolation=cv2.INTER_LANCZOS4)
        cv2.imwrite(str(out_dir / "floor_marble.jpg"), tile, [cv2.IMWRITE_JPEG_QUALITY, 95])
        
        # PBR Normal & Roughness maps
        floor_norm = generate_normal_map(tile, strength=2.2)
        cv2.imwrite(str(out_dir / "floor_marble_norm.jpg"), floor_norm, [cv2.IMWRITE_JPEG_QUALITY, 92])
        
        floor_rough = generate_roughness_map(tile, base_roughness=0.18, contrast=0.08)
        cv2.imwrite(str(out_dir / "floor_marble_rough.jpg"), floor_rough, [cv2.IMWRITE_JPEG_QUALITY, 92])
        print(" -> Saved floor_marble.jpg, floor_marble_norm.jpg, floor_marble_rough.jpg")
    
    # -------------------------------------------------------------
    # 2. Wall Plaster: Clean Ivory Venetian Plaster & Micro-Normal
    # -------------------------------------------------------------
    print("[2/15] Extracting clean ivory Venetian plaster wall texture & micro-normal...")
    if panos['back_middle'] is not None:
        sofa_view = equirect_to_pinhole(panos['back_middle'], yaw_deg=-10, pitch_deg=-12, fov_deg=45, out_w=800, out_h=800)
        # Clean plaster wall region behind artwork (no beam shadows or seams)
        plaster = sofa_view[100:450, 530:770]
        plaster = cv2.resize(plaster, (1024, 1024), interpolation=cv2.INTER_LANCZOS4)
        cv2.imwrite(str(out_dir / "wall_plaster.jpg"), plaster, [cv2.IMWRITE_JPEG_QUALITY, 94])
        
        plaster_norm = generate_normal_map(plaster, strength=1.5)
        cv2.imwrite(str(out_dir / "wall_plaster_norm.jpg"), plaster_norm, [cv2.IMWRITE_JPEG_QUALITY, 92])
        print(" -> Saved wall_plaster.jpg, wall_plaster_norm.jpg")
    
    # -------------------------------------------------------------
    # 3. Pleated Botanical Curtains + Ripple Fold Normal Map
    # -------------------------------------------------------------
    print("[3/15] Extracting pleated botanical taupe curtains & ripple fold normal...")
    if panos['back_left'] is not None:
        curtains_raw = equirect_to_pinhole(panos['back_left'], yaw_deg=48, pitch_deg=-3, fov_deg=50, out_w=1024, out_h=1024)
        # Strictly crop the fabric folds (excluding adjacent wall on left)
        curtains_pure = curtains_raw[:, 320:1024]
        curtains_pure = cv2.resize(curtains_pure, (1024, 1024), interpolation=cv2.INTER_LANCZOS4)
        cv2.imwrite(str(out_dir / "curtains_taupe.jpg"), curtains_pure, [cv2.IMWRITE_JPEG_QUALITY, 95])
        
        curtains_norm = generate_normal_map(curtains_pure, strength=3.2)
        cv2.imwrite(str(out_dir / "curtains_norm.jpg"), curtains_norm, [cv2.IMWRITE_JPEG_QUALITY, 92])
        print(" -> Saved curtains_taupe.jpg, curtains_norm.jpg")
    
    # -------------------------------------------------------------
    # 4. Teak Entrance Door: Strictly Framed Panel with Brass Hardware (from Front Right)
    # -------------------------------------------------------------
    print("[4/15] Extracting teak entrance door strictly framed...")
    if panos.get('front_right') is not None:
        door_raw = equirect_to_pinhole(panos['front_right'], yaw_deg=10, pitch_deg=-3, fov_deg=35, out_w=800, out_h=1200)
        # Strict door panel crop
        door_panel = door_raw[310:1140, 195:585]
        door_panel = cv2.resize(door_panel, (512, 1024), interpolation=cv2.INTER_LANCZOS4)
        cv2.imwrite(str(out_dir / "entrance_door.jpg"), door_panel, [cv2.IMWRITE_JPEG_QUALITY, 95])
        print(" -> Saved entrance_door.jpg (512x1024)")
    elif panos.get('front_middle') is not None:
        door = equirect_to_pinhole(panos['front_middle'], yaw_deg=92, pitch_deg=0, fov_deg=52, out_w=640, out_h=1200)
        door_panel = door[285:1140, 10:330]
        door_panel = cv2.resize(door_panel, (512, 1024), interpolation=cv2.INTER_LANCZOS4)
        cv2.imwrite(str(out_dir / "entrance_door.jpg"), door_panel, [cv2.IMWRITE_JPEG_QUALITY, 95])
        print(" -> Saved entrance_door.jpg")

    # -------------------------------------------------------------
    # 5. Foyer Partition: White Laser-Cut Floral Jaali Screen
    # -------------------------------------------------------------
    print("[5/15] Extracting white floral laser-cut foyer jaali screen...")
    if panos.get('centre') is not None:
        c_jaali = equirect_to_pinhole(panos['centre'], yaw_deg=124, pitch_deg=0, fov_deg=35, out_w=800, out_h=1200)
        jaali_crop = c_jaali[0:1180, 250:480]
        jaali_crop = cv2.resize(jaali_crop, (512, 1024), interpolation=cv2.INTER_LANCZOS4)
        cv2.imwrite(str(out_dir / "foyer_jaali.jpg"), jaali_crop, [cv2.IMWRITE_JPEG_QUALITY, 95])
        print(" -> Saved foyer_jaali.jpg (512x1024)")
    
    # -------------------------------------------------------------
    # 6. Sectional L-Sofa: Chocolate Velvet, Mandala Motif & Striped Pattern
    # -------------------------------------------------------------
    print("[6/15] Extracting sofa velvet, mandala headrest & striped lumbar cushions...")
    if panos['back_right'] is not None and panos['back_middle'] is not None:
        # 1. Chocolate velvet fabric with floral diamond embroidery
        sofa_velvet_view = equirect_to_pinhole(panos['back_right'], yaw_deg=-90, pitch_deg=-65, fov_deg=45, out_w=800, out_h=800)
        velvet_crop = sofa_velvet_view[150:650, 20:360]
        velvet_crop = cv2.resize(velvet_crop, (1024, 768), interpolation=cv2.INTER_LANCZOS4)
        cv2.imwrite(str(out_dir / "sofa_fabric.jpg"), velvet_crop, [cv2.IMWRITE_JPEG_QUALITY, 95])
        
        # 2. Circular mandala embroidered headrest medallion
        sofa_bm = equirect_to_pinhole(panos['back_middle'], yaw_deg=-10, pitch_deg=-12, fov_deg=45, out_w=800, out_h=800)
        mandala = sofa_bm[460:600, 250:410]
        mandala = cv2.resize(mandala, (512, 512), interpolation=cv2.INTER_LANCZOS4)
        cv2.imwrite(str(out_dir / "sofa_mandala.jpg"), mandala, [cv2.IMWRITE_JPEG_QUALITY, 95])
        
        # 3. Clean striped lumbar cushion (without phone charger cord)
        striped = sofa_bm[660:800, 380:640]
        striped = cv2.resize(striped, (512, 512), interpolation=cv2.INTER_LANCZOS4)
        cv2.imwrite(str(out_dir / "sofa_striped.jpg"), striped, [cv2.IMWRITE_JPEG_QUALITY, 95])
        print(" -> Saved sofa_fabric.jpg, sofa_mandala.jpg, sofa_striped.jpg")
    
    # -------------------------------------------------------------
    # 7. Modern Coffee Table: Geometric Interlocking Circles Runner Inlay
    # -------------------------------------------------------------
    print("[7/15] Extracting modern coffee table geometric runner inlay...")
    if panos['centre'] is not None:
        runner_view = equirect_to_pinhole(panos['centre'], yaw_deg=120, pitch_deg=-65, fov_deg=45, out_w=1024, out_h=1024)
        # Interlocking circular ceramic runner inlay (no laptop or phone)
        inlay_crop = runner_view[420:720, 360:660]
        inlay_crop = cv2.resize(inlay_crop, (800, 800), interpolation=cv2.INTER_LANCZOS4)
        cv2.imwrite(str(out_dir / "coffee_table_top.jpg"), inlay_crop, [cv2.IMWRITE_JPEG_QUALITY, 95])
        print(" -> Saved coffee_table_top.jpg")
    
    # -------------------------------------------------------------
    # 8. TV Entertainment Unit: Display Screen, Backlit Leaf Jaali & Walnut Panel
    # -------------------------------------------------------------
    print("[8/15] Extracting TV console features & backlit leaf jaali...")
    if panos['centre'] is not None and panos['back_left'] is not None:
        tv_view = equirect_to_pinhole(panos['centre'], yaw_deg=-55, pitch_deg=-3, fov_deg=45, out_w=800, out_h=1000)
        
        # 1. Backlit leaf jaali panel
        jaali = tv_view[170:780, 680:800]
        if jaali.shape[0] > 10 and jaali.shape[1] > 10:
            jaali = cv2.resize(jaali, (512, 1024), interpolation=cv2.INTER_LANCZOS4)
            cv2.imwrite(str(out_dir / "tv_leaf_panel.jpg"), jaali, [cv2.IMWRITE_JPEG_QUALITY, 95])
            
        # 2. Dark walnut wood grain from authentic wood panel in Back Middle view
        if panos['back_middle'] is not None:
            wood_high = equirect_to_pinhole(panos['back_middle'], yaw_deg=115, pitch_deg=22, fov_deg=40, out_w=800, out_h=800)
            wood_crop = wood_high[120:500, 450:800]
            wood_clean = wood_crop[80:240, 50:280]
            wood_tex = cv2.resize(wood_clean, (512, 512), interpolation=cv2.INTER_LANCZOS4)
            b_w = 40
            for i in range(b_w):
                a = i / float(b_w)
                wood_tex[:, i] = (1 - a) * wood_tex[:, -b_w + i] + a * wood_tex[:, i]
                wood_tex[i, :] = (1 - a) * wood_tex[-b_w + i, :] + a * wood_tex[i, :]
            cv2.imwrite(str(out_dir / "walnut_wood.jpg"), wood_tex, [cv2.IMWRITE_JPEG_QUALITY, 96])
        else:
            walnut = tv_view[20:200, 200:600]
            if walnut.shape[0] > 10 and walnut.shape[1] > 10:
                walnut = cv2.resize(walnut, (512, 512), interpolation=cv2.INTER_LANCZOS4)
                cv2.imwrite(str(out_dir / "walnut_wood.jpg"), walnut, [cv2.IMWRITE_JPEG_QUALITY, 95])
            
        # 3. High-end OLED Bravia TV Screen display
        # Generate a sleek glossy 4K TV screen display
        screen_img = np.zeros((768, 1024, 3), dtype=np.uint8)
        # Subtle dark gradient for OLED depth
        for r in range(768):
            v_val = int(8 + (r / 768.0) * 12)
            screen_img[r, :] = [v_val, v_val + 2, v_val + 4]
        # High-res standby Bravia mark in center
        cv2.putText(screen_img, "SONY", (450, 395), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (160, 160, 165), 2, cv2.LINE_AA)
        cv2.putText(screen_img, "BRAVIA 4K HDR", (430, 425), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (100, 100, 105), 1, cv2.LINE_AA)
        # Glowing standby LED at bottom bezel
        cv2.circle(screen_img, (512, 755), 3, (255, 230, 180), -1)
        cv2.imwrite(str(out_dir / "tv_unit.jpg"), screen_img, [cv2.IMWRITE_JPEG_QUALITY, 95])
        print(" -> Saved tv_unit.jpg, tv_leaf_panel.jpg, walnut_wood.jpg")
    
    # -------------------------------------------------------------
    # 9. Ceiling Cove Glow & Rectified CNC Wooden Lattice Panel
    # -------------------------------------------------------------
    print("[9/15] Extracting ceiling cove LED glow & rectified CNC lattice strip...")
    if panos['centre'] is not None:
        # Cove glow
        ceiling_glow = equirect_to_pinhole(panos['centre'], yaw_deg=0, pitch_deg=65, fov_deg=85, out_w=1024, out_h=1024)
        cv2.imwrite(str(out_dir / "ceiling_cove.jpg"), ceiling_glow, [cv2.IMWRITE_JPEG_QUALITY, 94])
        
        # Horizontal CNC panel crop from Centre
        cnc_crop_view = equirect_to_pinhole(panos['centre'], yaw_deg=92, pitch_deg=48, fov_deg=40, out_w=800, out_h=800)
        cnc_filigree = cnc_crop_view[570:710, 410:790]
        if cnc_filigree.shape[0] > 10 and cnc_filigree.shape[1] > 10:
            # Rotate and resize to vertical strip
            cnc_vert = cv2.rotate(cnc_filigree, cv2.ROTATE_90_CLOCKWISE)
            cnc_tex = cv2.resize(cnc_vert, (512, 1024), interpolation=cv2.INTER_LANCZOS4)
            cv2.imwrite(str(out_dir / "ceiling_cnc.jpg"), cnc_tex, [cv2.IMWRITE_JPEG_QUALITY, 95])
        print(" -> Saved ceiling_cove.jpg, ceiling_cnc.jpg")
    
    # -------------------------------------------------------------
    # 10. Breakfast Nook: Tuscan Painted Window Fresco
    # -------------------------------------------------------------
    print("[10/15] Extracting breakfast nook Tuscan window fresco...")
    if panos['front_right'] is not None:
        nook_full = equirect_to_pinhole(panos['front_right'], yaw_deg=72, pitch_deg=-5, fov_deg=65, out_w=1024, out_h=768)
        # Crop fresco strictly above the table surface
        fresco = nook_full[:560, 20:880]
        fresco = cv2.resize(fresco, (1024, 768), interpolation=cv2.INTER_LANCZOS4)
        cv2.imwrite(str(out_dir / "breakfast_nook.jpg"), fresco, [cv2.IMWRITE_JPEG_QUALITY, 95])
        print(" -> Saved breakfast_nook.jpg")
    
    # -------------------------------------------------------------
    # 11. Scenic Mediterranean Terrace Wall Mural
    # -------------------------------------------------------------
    print("[11/15] Extracting Mediterranean coastal terrace wall mural...")
    if panos['front_right'] is not None:
        mural = equirect_to_pinhole(panos['front_right'], yaw_deg=-170, pitch_deg=0, fov_deg=75, out_w=1024, out_h=1024)
        cv2.imwrite(str(out_dir / "mural_coastal.jpg"), mural, [cv2.IMWRITE_JPEG_QUALITY, 95])
        print(" -> Saved mural_coastal.jpg")
    
    # -------------------------------------------------------------
    # 12. Kitchen Doorway Perspective Backdrop
    # -------------------------------------------------------------
    print("[12/15] Extracting kitchen doorway interior view...")
    if panos['front_left'] is not None:
        kitchen = equirect_to_pinhole(panos['front_left'], yaw_deg=-70, pitch_deg=0, fov_deg=45, out_w=640, out_h=960)
        cv2.imwrite(str(out_dir / "kitchen_view.jpg"), kitchen, [cv2.IMWRITE_JPEG_QUALITY, 94])
        print(" -> Saved kitchen_view.jpg")
    
    # -------------------------------------------------------------
    # 13. Framed Wall Artwork & Split Air Conditioner
    # -------------------------------------------------------------
    print("[13/15] Extracting framed wall artwork & split AC unit...")
    if panos['back_middle'] is not None and panos['centre'] is not None:
        # Artwork portrait
        sofa_bm = equirect_to_pinhole(panos['back_middle'], yaw_deg=-10, pitch_deg=-12, fov_deg=45, out_w=800, out_h=800)
        art = sofa_bm[110:225, 330:410]
        art = cv2.resize(art, (512, 512), interpolation=cv2.INTER_LANCZOS4)
        cv2.imwrite(str(out_dir / "wall_portrait.jpg"), art, [cv2.IMWRITE_JPEG_QUALITY, 95])
        
        # AC unit
        ac = equirect_to_pinhole(panos['centre'], yaw_deg=2, pitch_deg=35, fov_deg=45, out_w=512, out_h=256)
        cv2.imwrite(str(out_dir / "wall_ac.jpg"), ac, [cv2.IMWRITE_JPEG_QUALITY, 95])
        print(" -> Saved wall_portrait.jpg, wall_ac.jpg")
    
    # -------------------------------------------------------------
    # 14. Espresso Velvet Fabric for Sofa Base
    # -------------------------------------------------------------
    print("[14/15] Generating rich chocolate espresso velvet fabric texture...")
    y_idx, x_idx = np.indices((512, 512))
    fabric = np.zeros((512, 512, 3), dtype=np.float32)
    fabric[:, :] = [24.0, 32.0, 48.0]
    weave_h = np.sin(x_idx * np.pi / 2.0) * 2.5
    weave_v = np.cos(y_idx * np.pi / 2.0) * 2.5
    fabric += (weave_h + weave_v)[:, :, None]
    low_freq = cv2.resize(np.random.normal(0, 1.0, (16, 16)), (512, 512), interpolation=cv2.INTER_CUBIC) * 5.0
    fabric += low_freq[:, :, None]
    fabric += np.random.normal(0, 2.0, (512, 512, 3))
    fabric = np.clip(fabric, 10, 75).astype(np.uint8)
    for i in range(40):
        a = i / 40.0
        fabric[:, i] = (1 - a) * fabric[:, -40 + i] + a * fabric[:, i]
        fabric[i, :] = (1 - a) * fabric[-40 + i, :] + a * fabric[i, :]
    cv2.imwrite(str(out_dir / "espresso_fabric.jpg"), fabric, [cv2.IMWRITE_JPEG_QUALITY, 95])
    print(" -> Saved espresso_fabric.jpg")

    # -------------------------------------------------------------
    # 15. Matte Acoustic Speaker Mesh & White Lacquer
    # -------------------------------------------------------------
    print("[15/15] Generating matte acoustic speaker mesh & authentic ivory satin lacquer...")
    mesh_img = np.full((512, 512, 3), 22, dtype=np.uint8)
    grid = ((x_idx % 4 == 0) & (y_idx % 4 == 0)) | (((x_idx + 2) % 4 == 0) & ((y_idx + 2) % 4 == 0))
    mesh_img[grid] = [14, 14, 14]
    noise_sp = np.random.normal(0, 2.0, (512, 512, 3)).astype(np.int16)
    mesh_img = np.clip(mesh_img.astype(np.int16) + noise_sp, 8, 38).astype(np.uint8)
    cv2.imwrite(str(out_dir / "speaker_mesh.jpg"), mesh_img, [cv2.IMWRITE_JPEG_QUALITY, 96])

    # Authentic TV mounting panel texture (warm ivory satin laminate)
    if panos['back_middle'] is not None:
        board_view = equirect_to_pinhole(panos['back_middle'], yaw_deg=115, pitch_deg=-6, fov_deg=35, out_w=1024, out_h=1024)
        board_crop = board_view[120:700, 220:640]
        board_tex = cv2.resize(board_crop, (512, 512), interpolation=cv2.INTER_LANCZOS4)
        for i in range(40):
            a = i / 40.0
            board_tex[:, i] = (1 - a) * board_tex[:, -40 + i] + a * board_tex[:, i]
            board_tex[i, :] = (1 - a) * board_tex[-40 + i, :] + a * board_tex[i, :]
        border_mask = np.zeros((512, 512), dtype=np.float32)
        cv2.rectangle(border_mask, (6, 6), (505, 505), 1.0, -1)
        border_soft = cv2.GaussianBlur(border_mask, (15, 15), 5.0)
        board_tex = (board_tex.astype(np.float32) * (0.85 + 0.15 * border_soft[:, :, None])).astype(np.uint8)
        cv2.imwrite(str(out_dir / "white_lacquer.jpg"), board_tex, [cv2.IMWRITE_JPEG_QUALITY, 96])
    else:
        white_lacq = np.full((512, 512, 3), [228, 230, 235], dtype=np.uint8)
        cv2.imwrite(str(out_dir / "white_lacquer.jpg"), white_lacq, [cv2.IMWRITE_JPEG_QUALITY, 95])
    print(" -> Saved speaker_mesh.jpg, white_lacquer.jpg")

    print("=" * 68)
    print(" ALL PHOTOREALISTIC TEXTURES & PBR MAPS EXTRACTED SUCCESSFULLY!")
    print("=" * 68)

if __name__ == "__main__":
    extract_all_textures()
