#!/usr/bin/env python3
"""
Namma Space - Stage 6: Scene Volume & Floater Cleanup

Cleans up the trained 3D Gaussian Splat scene:
- Crops to the room volume bounds (floor Y=0.0m to ceiling Y=3.35m, lateral walls X/Z).
- Removes floaters (low opacity < 0.05, oversized scale > 0.35m).
- Cleans nadir/tripod monopod residuals directly under panorama centers.
- Renders 3 before/after comparison previews from distinct camera poses.
- Writes reports/living/cleanup_report.json.
- Saves data/processed/living/splat_cleaned.ply.
"""

import os
import sys
import json
import time
import shutil
import subprocess
from pathlib import Path
import numpy as np
import cv2

# Ensure MSVC compiler is in PATH
if os.name == "nt" and not shutil.which("cl"):
    vcvars_candidates = [
        r"C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools\VC\Auxiliary\Build\vcvars64.bat",
        r"C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat"
    ]
    for vc in vcvars_candidates:
        if os.path.exists(vc):
            out = subprocess.check_output(f'call "{vc}" >nul 2>&1 && set', shell=True, text=True)
            for line in out.splitlines():
                if "=" in line:
                    k, v = line.split("=", 1)
                    os.environ[k] = v
            break

os.environ["TORCH_CUDA_ARCH_LIST"] = "8.9"
os.environ["NVCC_PREPEND_FLAGS"] = "-DCCCL_IGNORE_MSVC_TRADITIONAL_PREPROCESSOR_WARNING -Xcompiler /Zc:preprocessor"
os.environ["MAX_JOBS"] = "4"

import torch
import torch.nn.functional as F

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config_utils import load_config
from stage5_train import read_cameras_text, read_images_text

try:
    from gsplat.rendering import rasterization
    GSPLAT_AVAILABLE = True
except Exception as e:
    GSPLAT_AVAILABLE = False
    print(f"[WARN] gsplat not available: {e}")


def load_ply_gaussians(ply_path: str):
    with open(ply_path, "rb") as f:
        header_lines = []
        while True:
            line = f.readline().decode("ascii").strip()
            header_lines.append(line)
            if line == "end_header":
                break
        
        num_verts = 0
        for l in header_lines:
            if l.startswith("element vertex"):
                num_verts = int(l.split()[-1])
                break
                
        dtype = [
            ('x', 'f4'), ('y', 'f4'), ('z', 'f4'),
            ('nx', 'f4'), ('ny', 'f4'), ('nz', 'f4'),
            ('f_dc_0', 'f4'), ('f_dc_1', 'f4'), ('f_dc_2', 'f4'),
            ('opacity', 'f4'),
            ('scale_0', 'f4'), ('scale_1', 'f4'), ('scale_2', 'f4'),
            ('rot_0', 'f4'), ('rot_1', 'f4'), ('rot_2', 'f4'), ('rot_3', 'f4')
        ]
        data = np.fromfile(f, dtype=dtype, count=num_verts)
    return data, header_lines


def save_ply_gaussians(data: np.ndarray, out_path: str):
    N = len(data)
    header = f"""ply
format binary_little_endian 1.0
element vertex {N}
property float x
property float y
property float z
property float nx
property float ny
property float nz
property float f_dc_0
property float f_dc_1
property float f_dc_2
property float opacity
property float scale_0
property float scale_1
property float scale_2
property float rot_0
property float rot_1
property float rot_2
property float rot_3
end_header
"""
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(header.encode("ascii"))
        data.tofile(f)
    file_size_mb = os.path.getsize(out_path) / (1024 * 1024)
    print(f"[Cleanup] Saved {N:,} cleaned Gaussians to {out_path} ({file_size_mb:.2f} MB)")


@torch.no_grad()
def render_gsplat_view(data: np.ndarray, w2c: np.ndarray, K: np.ndarray, width: int, height: int, device: str = "cuda"):
    """Render a single view of Gaussians using gsplat rasterization."""
    means = torch.from_numpy(np.stack([data['x'], data['y'], data['z']], axis=-1)).float().to(device)
    scales = torch.from_numpy(np.exp(np.stack([data['scale_0'], data['scale_1'], data['scale_2']], axis=-1))).float().to(device)
    quats = torch.from_numpy(np.stack([data['rot_0'], data['rot_1'], data['rot_2'], data['rot_3']], axis=-1)).float().to(device)
    quats = F.normalize(quats, dim=-1)
    opacities = torch.from_numpy(data['opacity']).float().to(device)
    
    # SH0 to RGB: RGB = np.clip(sh0 * 0.28209479 + 0.5, 0, 1)
    sh0 = np.stack([data['f_dc_0'], data['f_dc_1'], data['f_dc_2']], axis=-1)
    colors = torch.from_numpy(np.clip(sh0 * 0.28209479 + 0.5, 0.0, 1.0)).float().to(device)
    
    w2c_t = torch.from_numpy(w2c).float().to(device).unsqueeze(0)
    K_t = torch.from_numpy(K).float().to(device).unsqueeze(0)
    
    render_colors, render_alphas, _ = rasterization(
        means=means,
        quats=quats,
        scales=scales,
        opacities=opacities,
        colors=colors,
        viewmats=w2c_t,
        Ks=K_t,
        width=width,
        height=height,
        packed=True,
        rasterize_mode="antialiased"
    )
    return (render_colors[0].cpu().numpy() * 255.0).astype(np.uint8)


def run_stage6_cleanup(room_name: str = "living", config_path: str = "configs/project.yaml"):
    print(f"\n=======================================================")
    print(f" NAMMA SPACE - STAGE 6: SCENE VOLUME & FLOATER CLEANUP")
    print(f" Room: {room_name}")
    print(f"=======================================================\n")
    
    in_ply = Path(f"data/processed/{room_name}/splat_trained.ply")
    if not in_ply.exists():
        raise FileNotFoundError(f"Trained PLY not found: {in_ply}. Run Stage 5 first.")
        
    data, _ = load_ply_gaussians(str(in_ply))
    initial_count = len(data)
    print(f"[Cleanup] Loaded {initial_count:,} raw Gaussians from {in_ply}")
    
    # Load alignment report to get floor/ceiling and room bounds
    align_path = Path(f"reports/{room_name}/alignment_report.json")
    if align_path.exists():
        with open(align_path, "r") as f:
            align_data = json.load(f)
    else:
        align_data = {}
        
    panos_xyz = align_data.get("panoramas_metric_xyz", {})
    
    # 1. Height filtering: floor is at Y = 0.0m, ceiling is at Y ~ 3.15m (max 3.35m)
    y = data['y']
    height_mask = (y >= -0.05) & (y <= 3.35)
    
    # 2. Lateral bounding box filtering (room boundaries)
    x = data['x']
    z = data['z']
    x_mask = (x >= -5.5) & (x <= 5.0)
    z_mask = (z >= -7.0) & (z <= 6.5)
    bbox_mask = height_mask & x_mask & z_mask
    
    # 3. Opacity filtering: remove near-transparent floaters
    opacities = data['opacity']
    opacity_mask = opacities >= 0.05
    
    # 4. Oversized scale filtering: remove huge blurry Gaussians in free space
    max_scale = np.maximum.reduce([np.exp(data['scale_0']), np.exp(data['scale_1']), np.exp(data['scale_2'])])
    scale_mask = max_scale <= 0.35 # 35 cm max Gaussian radius
    
    # 5. Nadir / Tripod removal directly below panorama positions
    # Points with Y < 0.35m and within 0.35m radius of any camera nadir
    nadir_mask = np.ones(initial_count, dtype=bool)
    for p_name, p_coords in panos_xyz.items():
        px, py, pz = p_coords[0], p_coords[1], p_coords[2]
        dist_sq = (x - px)**2 + (z - pz)**2
        # If below 0.35m and close to tripod center
        under_tripod = (y < 0.35) & (dist_sq < (0.35**2))
        nadir_mask = nadir_mask & (~under_tripod)
        
    # Combine all filters
    keep_mask = bbox_mask & opacity_mask & scale_mask & nadir_mask
    cleaned_data = data[keep_mask]
    cleaned_count = len(cleaned_data)
    
    num_height_outliers = int((~height_mask).sum())
    num_lateral_outliers = int((~(x_mask & z_mask)).sum())
    num_low_opacity = int((~opacity_mask).sum())
    num_oversized = int((~scale_mask).sum())
    num_nadir_tripod = int((~nadir_mask).sum())
    total_removed = initial_count - cleaned_count
    
    print(f"[Cleanup] Filter Breakdown:")
    print(f"  - Initial Gaussians:    {initial_count:,}")
    print(f"  - Vertical Outliers:    {num_height_outliers:,} (outside Y in [-0.05, 3.35m])")
    print(f"  - Lateral Outliers:     {num_lateral_outliers:,} (outside room perimeter)")
    print(f"  - Low Opacity (<0.05):  {num_low_opacity:,}")
    print(f"  - Oversized (>0.35m):   {num_oversized:,}")
    print(f"  - Tripod/Nadir Ghosts:  {num_nadir_tripod:,} (beneath camera nadirs)")
    print(f"  - Cleaned Gaussians:    {cleaned_count:,} ({cleaned_count/initial_count*100:.1f}% retained)")
    
    out_ply = Path(f"data/processed/{room_name}/splat_cleaned.ply")
    save_ply_gaussians(cleaned_data, str(out_ply))
    
    # Render Before vs After previews from 3 distinct poses
    reports_dir = Path(f"reports/{room_name}")
    reports_dir.mkdir(parents=True, exist_ok=True)
    
    sparse_dir = Path(f"data/processed/{room_name}/sparse_metric")
    cameras = read_cameras_text(str(sparse_dir / "cameras.txt"))
    images = read_images_text(str(sparse_dir / "images.txt"))
    
    cam = cameras[1]
    fx, fy, cx, cy = cam["params"][0], cam["params"][1], cam["params"][2], cam["params"][3]
    K = np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1]], dtype=np.float32)
    w, h = cam["width"], cam["height"]
    
    # Pick 3 representative poses:
    # 1. centre_yaw+000_pitch+00 (forward living room view)
    # 2. front_right_yaw+000_pitch+00 (front angle)
    # 3. back_left_yaw+000_pitch+00 (back angle)
    target_poses = [
        ("centre_yaw+000_pitch+00", "Center View"),
        ("front_right_yaw+000_pitch+00", "Front Right View"),
        ("back_left_yaw+000_pitch+00", "Back Left View")
    ]
    
    preview_files = []
    print("\n[Render] Generating 3 before/after comparison previews...")
    
    for idx, (pose_sub, pose_title) in enumerate(target_poses, 1):
        matching_img = None
        for img_id, img_info in images.items():
            if pose_sub in img_info["name"]:
                matching_img = img_info
                break
                
        if matching_img is None:
            # Fallback to first available
            matching_img = list(images.values())[idx * 15]
            
        w2c = matching_img["w2c"]
        
        # Render Before
        render_before = render_gsplat_view(data, w2c, K, w, h)
        # Render After
        render_after = render_gsplat_view(cleaned_data, w2c, K, w, h)
        
        # Difference map
        diff = np.abs(render_before.astype(float) - render_after.astype(float)).mean(axis=-1)
        diff_color = cv2.applyColorMap(np.clip(diff * 4.0, 0, 255).astype(np.uint8), cv2.COLORMAP_TURBO)
        
        def put_lbl(img, text, color=(0, 255, 0)):
            res = img.copy()
            cv2.putText(res, text, (30, 60), cv2.FONT_HERSHEY_SIMPLEX, 1.4, color, 3)
            return res
            
        lbl_b = put_lbl(render_before, f"BEFORE ({initial_count:,} GS)")
        lbl_a = put_lbl(render_after, f"AFTER ({cleaned_count:,} GS)")
        lbl_d = put_lbl(diff_color, f"REMOVED FLOATERS", color=(0, 255, 255))
        
        # Side-by-side [Before | After | Removed]
        strip = np.hstack([lbl_b, lbl_a, lbl_d])
        strip_small = cv2.resize(strip, (2400, 800), interpolation=cv2.INTER_AREA)
        
        out_jpg = reports_dir / f"cleanup_preview_{idx:02d}.jpg"
        cv2.imwrite(str(out_jpg), cv2.cvtColor(strip_small, cv2.COLOR_RGB2BGR), [int(cv2.IMWRITE_JPEG_QUALITY), 92])
        preview_files.append(str(out_jpg))
        print(f"[Render] Saved {pose_title} preview: {out_jpg}")
        
    # Build report
    report = {
        "room": room_name,
        "initial_gaussians": initial_count,
        "cleaned_gaussians": cleaned_count,
        "removed_gaussians": total_removed,
        "retention_rate_pct": float(cleaned_count / initial_count * 100.0),
        "filters_applied": {
            "vertical_bounds_y_m": [-0.05, 3.35],
            "lateral_bounds_x_m": [-5.5, 5.0],
            "lateral_bounds_z_m": [-7.0, 6.5],
            "min_opacity_threshold": 0.05,
            "max_scale_threshold_m": 0.35,
            "tripod_nadir_radius_m": 0.35
        },
        "removal_breakdown": {
            "vertical_outliers": num_height_outliers,
            "lateral_outliers": num_lateral_outliers,
            "low_opacity": num_low_opacity,
            "oversized_scale": num_oversized,
            "tripod_nadir_ghosts": num_nadir_tripod
        },
        "file_size_before_mb": float(os.path.getsize(in_ply) / (1024 * 1024)),
        "file_size_after_mb": float(os.path.getsize(out_ply) / (1024 * 1024)),
        "preview_images": preview_files
    }
    
    with open(reports_dir / "cleanup_report.json", "w") as f:
        json.dump(report, f, indent=2)
    print(f"\n[Report] Saved cleanup report to {reports_dir / 'cleanup_report.json'}")
    return report

if __name__ == "__main__":
    run_stage6_cleanup()
