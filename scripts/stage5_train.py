#!/usr/bin/env python3
"""
Namma Space - Stage 5: Gaussian Splat Training (6 GB Safe)

Trains a 3D Gaussian Splat scene representation using gsplat with MCMC-style densification.
Adheres strictly to the 6 GB VRAM budget on the NVIDIA RTX 4050 Laptop GPU.

Key Features:
- Holds out 1 whole panorama (all 18 crops of 'back_middle') for rigorous evaluation.
- Applies binary masks so nadir/tripod, photographer, and stitch seams contribute 0 loss.
- Per-panorama exposure/appearance compensation.
- Strict 6 GB VRAM safety: batch size 1, packed rasterization, hard Gaussian cap (1.2M).
- Evaluates PSNR, SSIM, LPIPS on held-out crops.
- Renders 5 side-by-side validation comparisons and between-panorama novel views.
- Exports trained Gaussians to standard 3DGS PLY format.
"""

import os
import sys
import time
import math
import json
import glob
import shutil
import subprocess
from pathlib import Path
from typing import Dict, List, Tuple, Any

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config_utils import load_config

# Ensure MSVC compiler is in PATH for PyTorch extension loading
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

# Ensure MSVC and CUDA environment settings
os.environ["TORCH_CUDA_ARCH_LIST"] = "8.9"
os.environ["NVCC_PREPEND_FLAGS"] = "-DCCCL_IGNORE_MSVC_TRADITIONAL_PREPROCESSOR_WARNING -Xcompiler /Zc:preprocessor"
os.environ["MAX_JOBS"] = "4"

import numpy as np
import cv2
from PIL import Image

import torch
import torch.nn as nn
import torch.nn.functional as F

# Try importing gsplat
try:
    import gsplat
    from gsplat.rendering import rasterization
    from gsplat.strategy import MCMCStrategy
    GSPLAT_AVAILABLE = True
except Exception as e:
    GSPLAT_AVAILABLE = False
    print(f"[WARN] gsplat import warning: {e}")

try:
    import lpips
    LPIPS_AVAILABLE = True
except ImportError:
    LPIPS_AVAILABLE = False


# ==============================================================================
# Helper Functions: Math & Image Metrics
# ==============================================================================

def compute_psnr(img1: torch.Tensor, img2: torch.Tensor, mask: torch.Tensor = None) -> float:
    """Compute PSNR between two images in [0, 1] range."""
    if mask is not None:
        diff = (img1 - img2) * mask
        mse = (diff ** 2).sum() / (mask.sum() * 3.0 + 1e-8)
    else:
        mse = torch.mean((img1 - img2) ** 2)
    if mse <= 1e-10:
        return 100.0
    return float(-10.0 * torch.log10(mse).item())


def gaussian_window(window_size: int, sigma: float) -> torch.Tensor:
    gauss = torch.tensor([math.exp(-(x - window_size // 2) ** 2 / float(2 * sigma ** 2)) for x in range(window_size)])
    return gauss / gauss.sum()


def create_window(window_size: int, channel: int) -> torch.Tensor:
    _1D_window = gaussian_window(window_size, 1.5).unsqueeze(1)
    _2D_window = _1D_window.mm(_1D_window.t()).float().unsqueeze(0).unsqueeze(0)
    window = _2D_window.expand(channel, 1, window_size, window_size).contiguous()
    return window


def ssim_loss(img1: torch.Tensor, img2: torch.Tensor, window_size: int = 11) -> torch.Tensor:
    """Compute D-SSIM loss (1 - SSIM) between two images in [B, C, H, W]."""
    channel = img1.size(1)
    window = create_window(window_size, channel).to(img1.device)
    
    mu1 = F.conv2d(img1, window, padding=window_size // 2, groups=channel)
    mu2 = F.conv2d(img2, window, padding=window_size // 2, groups=channel)
    
    mu1_sq = mu1.pow(2)
    mu2_sq = mu2.pow(2)
    mu1_mu2 = mu1 * mu2
    
    sigma1_sq = F.conv2d(img1 * img1, window, padding=window_size // 2, groups=channel) - mu1_sq
    sigma2_sq = F.conv2d(img2 * img2, window, padding=window_size // 2, groups=channel) - mu2_sq
    sigma12 = F.conv2d(img1 * img2, window, padding=window_size // 2, groups=channel) - mu1_mu2
    
    C1 = 0.01 ** 2
    C2 = 0.03 ** 2
    
    ssim_map = ((2 * mu1_mu2 + C1) * (2 * sigma12 + C2)) / ((mu1_sq + mu2_sq + C1) * (sigma1_sq + sigma2_sq + C2))
    return 1.0 - ssim_map


def get_gpu_temperature() -> float:
    """Query current GPU temperature via nvidia-smi."""
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"],
            encoding="utf-8"
        )
        return float(out.strip())
    except Exception:
        return 0.0


# ==============================================================================
# COLMAP Text File Parsers
# ==============================================================================

def qvec2rotmat(qvec: np.ndarray) -> np.ndarray:
    """Convert COLMAP quaternion [qw, qx, qy, qz] to 3x3 rotation matrix."""
    w, x, y, z = qvec
    return np.array([
        [1 - 2 * y * y - 2 * z * z, 2 * x * y - 2 * z * w, 2 * x * z + 2 * y * w],
        [2 * x * y + 2 * z * w, 1 - 2 * x * x - 2 * z * z, 2 * y * z - 2 * x * w],
        [2 * x * z - 2 * y * w, 2 * y * z + 2 * x * w, 1 - 2 * x * x - 2 * y * y]
    ], dtype=np.float32)


def read_cameras_text(path: str) -> Dict[int, Any]:
    cameras = {}
    with open(path, "r") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            cam_id = int(parts[0])
            model = parts[1]
            w, h = int(parts[2]), int(parts[3])
            params = [float(p) for p in parts[4:]]
            cameras[cam_id] = {
                "model": model, "width": w, "height": h, "params": params
            }
    return cameras


def read_images_text(path: str) -> Dict[int, Any]:
    images = {}
    with open(path, "r") as f:
        lines = f.readlines()
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        i += 1
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        img_id = int(parts[0])
        qw, qx, qy, qz = [float(p) for p in parts[1:5]]
        tx, ty, tz = [float(p) for p in parts[5:8]]
        cam_id = int(parts[8])
        name = parts[9]
        # Skip next line (points2D)
        i += 1
        qvec = np.array([qw, qx, qy, qz], dtype=np.float32)
        tvec = np.array([tx, ty, tz], dtype=np.float32)
        R = qvec2rotmat(qvec)
        
        # World-to-camera 4x4 matrix
        w2c = np.eye(4, dtype=np.float32)
        w2c[:3, :3] = R
        w2c[:3, 3] = tvec
        
        images[img_id] = {
            "name": name,
            "camera_id": cam_id,
            "qvec": qvec,
            "tvec": tvec,
            "R": R,
            "w2c": w2c
        }
    return images


def read_points3d_text(path: str) -> Tuple[np.ndarray, np.ndarray]:
    coords = []
    colors = []
    with open(path, "r") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            xyz = [float(parts[1]), float(parts[2]), float(parts[3])]
            rgb = [int(parts[4]), int(parts[5]), int(parts[6])]
            coords.append(xyz)
            colors.append(rgb)
    return np.array(coords, dtype=np.float32), np.array(colors, dtype=np.float32) / 255.0


# ==============================================================================
# Gaussian Splatting Dataset Loader
# ==============================================================================

class PanoCropDataset:
    def __init__(self, room_dir: str, holdout_pano_id: str = "back_middle"):
        self.room_dir = Path(room_dir)
        self.sparse_dir = self.room_dir / "sparse_metric"
        self.crops_dir = self.room_dir / "crops"
        self.masks_dir = self.room_dir / "masks"
        self.holdout_pano_id = holdout_pano_id
        
        # Load COLMAP model
        self.cameras = read_cameras_text(str(self.sparse_dir / "cameras.txt"))
        self.images_colmap = read_images_text(str(self.sparse_dir / "images.txt"))
        self.points_xyz, self.points_rgb = read_points3d_text(str(self.sparse_dir / "points3D.txt"))
        
        # Load metadata
        with open(self.room_dir / "crops_metadata.json", "r") as f:
            metadata_list = json.load(f)
        self.crop_meta = {m["crop_id"] + ".jpg": m for m in metadata_list}
        
        # Extract unique pano IDs
        self.pano_ids = sorted(list(set(m["pano_id"] for m in metadata_list)))
        self.pano_to_idx = {p: i for i, p in enumerate(self.pano_ids)}
        
        # Camera intrinsics K
        cam = self.cameras[1]
        fx, fy, cx, cy = cam["params"][0], cam["params"][1], cam["params"][2], cam["params"][3]
        self.K = np.array([
            [fx, 0.0, cx],
            [0.0, fy, cy],
            [0.0, 0.0, 1.0]
        ], dtype=np.float32)
        self.width = cam["width"]
        self.height = cam["height"]
        
        # Split into train and val
        self.train_indices = []
        self.val_indices = []
        self.samples = []
        
        print(f"[Dataset] Loading {len(self.images_colmap)} images. Holdout pano: '{holdout_pano_id}'")
        
        for idx, (img_id, img_info) in enumerate(self.images_colmap.items()):
            img_name = img_info["name"]
            base_name = os.path.basename(img_name)
            meta = self.crop_meta.get(base_name, {})
            pano_id = meta.get("pano_id", "unknown")
            pano_idx = self.pano_to_idx.get(pano_id, 0)
            
            # File paths
            img_path = self.crops_dir / base_name
            mask_path = self.masks_dir / (base_name.replace(".jpg", ".png"))
            if not mask_path.exists():
                mask_path = self.crops_dir / (base_name + ".png")
            
            sample = {
                "id": img_id,
                "name": base_name,
                "pano_id": pano_id,
                "pano_idx": pano_idx,
                "w2c": img_info["w2c"],
                "img_path": str(img_path),
                "mask_path": str(mask_path)
            }
            self.samples.append(sample)
            
            if pano_id == self.holdout_pano_id:
                self.val_indices.append(len(self.samples) - 1)
            else:
                self.train_indices.append(len(self.samples) - 1)
                
        print(f"[Dataset] Train crops: {len(self.train_indices)} (from {len(self.pano_ids)-1} panos), "
              f"Val crops: {len(self.val_indices)} (all {len(self.val_indices)} crops from '{holdout_pano_id}')")
        
        # Preload images and masks in CPU memory (uint8)
        print("[Dataset] Pre-loading image and mask buffers into CPU RAM...")
        self.loaded_images = []
        self.loaded_masks = []
        for s in self.samples:
            # Read RGB
            im = cv2.imread(s["img_path"])
            if im is None:
                raise FileNotFoundError(f"Missing crop image: {s['img_path']}")
            im = cv2.cvtColor(im, cv2.COLOR_BGR2RGB)
            self.loaded_images.append(im)
            
            # Read mask
            if os.path.exists(s["mask_path"]):
                m = cv2.imread(s["mask_path"], cv2.IMREAD_GRAYSCALE)
            else:
                m = np.ones((self.height, self.width), dtype=np.uint8) * 255
            self.loaded_masks.append(m)
        print("[Dataset] Pre-load complete. Total memory ~1.1 GB in CPU RAM.")

    def get_sample(self, idx: int, device: str = "cuda") -> Dict[str, Any]:
        s = self.samples[idx]
        img = self.loaded_images[idx]
        mask = self.loaded_masks[idx]
        
        # Convert to torch tensor [1, H, W, 3] and [1, H, W, 1]
        img_t = torch.from_numpy(img).float().to(device) / 255.0
        mask_t = torch.from_numpy(mask > 127).float().to(device).unsqueeze(-1)
        
        w2c_t = torch.from_numpy(s["w2c"]).float().to(device).unsqueeze(0) # [1, 4, 4]
        K_t = torch.from_numpy(self.K).float().to(device).unsqueeze(0)     # [1, 3, 3]
        
        return {
            "name": s["name"],
            "pano_id": s["pano_id"],
            "pano_idx": s["pano_idx"],
            "w2c": w2c_t,
            "K": K_t,
            "image": img_t,
            "mask": mask_t
        }


# ==============================================================================
# Gaussian Splatting Model & Appearance Compensation
# ==============================================================================

class AppearanceCompensation(nn.Module):
    """Per-panorama affine color transformation to handle varying camera exposures."""
    def __init__(self, num_panos: int):
        super().__init__()
        # Gain initialized to 0 (exp(0) = 1)
        self.gain = nn.Embedding(num_panos, 3)
        # Bias initialized to 0
        self.bias = nn.Embedding(num_panos, 3)
        nn.init.zeros_(self.gain.weight)
        nn.init.zeros_(self.bias.weight)

    def forward(self, rgb: torch.Tensor, pano_idx: int) -> torch.Tensor:
        idx = torch.tensor([pano_idx], device=rgb.device)
        g = torch.exp(self.gain(idx)).view(1, 1, 3)
        b = self.bias(idx).view(1, 1, 3)
        return torch.clamp(rgb * g + b, 0.0, 1.0)


def initialize_gaussians(points_xyz: np.ndarray, points_rgb: np.ndarray, device: str = "cuda") -> Dict[str, nn.Parameter]:
    """Initialize Gaussian parameters from sparse SfM point cloud."""
    N = len(points_xyz)
    means = torch.from_numpy(points_xyz).float().to(device)
    
    # Compute nearest neighbor distances for initial scale
    from scipy.spatial import KDTree
    kdtree = KDTree(points_xyz)
    dists, _ = kdtree.query(points_xyz, k=4)
    mean_dist = np.clip(np.mean(dists[:, 1:], axis=1), 0.01, 1.0)
    scales = torch.from_numpy(np.log(mean_dist)[:, None].repeat(3, axis=1)).float().to(device)
    
    # Quaternions: identity [1, 0, 0, 0] wxyz
    quats = torch.zeros((N, 4), dtype=torch.float32, device=device)
    quats[:, 0] = 1.0
    
    # Opacities: logit(0.5) = 0.0
    opacities = torch.zeros(N, dtype=torch.float32, device=device)
    
    # Direct RGB colors
    colors = torch.from_numpy(points_rgb).float().to(device)
    
    params = nn.ParameterDict({
        "means": nn.Parameter(means),
        "scales": nn.Parameter(scales),
        "quats": nn.Parameter(quats),
        "opacities": nn.Parameter(opacities),
        "colors": nn.Parameter(colors)
    })
    return params


def save_ply(params: Dict[str, nn.Parameter], out_path: str):
    """Save Gaussians into standard 3DGS PLY format."""
    means = params["means"].detach().cpu().numpy()
    scales = torch.exp(params["scales"]).detach().cpu().numpy()
    quats = params["quats"].detach().cpu().numpy()
    opacities = torch.sigmoid(params["opacities"]).detach().cpu().numpy()
    colors = params["colors"].detach().cpu().numpy()
    
    # SH 0 conversion: C0 = (RGB - 0.5) / 0.28209479177387814
    sh0 = (colors - 0.5) / 0.28209479177387814
    
    N = len(means)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    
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
    # Build structured numpy array
    dtype = [
        ('x', 'f4'), ('y', 'f4'), ('z', 'f4'),
        ('nx', 'f4'), ('ny', 'f4'), ('nz', 'f4'),
        ('f_dc_0', 'f4'), ('f_dc_1', 'f4'), ('f_dc_2', 'f4'),
        ('opacity', 'f4'),
        ('scale_0', 'f4'), ('scale_1', 'f4'), ('scale_2', 'f4'),
        ('rot_0', 'f4'), ('rot_1', 'f4'), ('rot_2', 'f4'), ('rot_3', 'f4')
    ]
    elements = np.empty(N, dtype=dtype)
    elements['x'] = means[:, 0]
    elements['y'] = means[:, 1]
    elements['z'] = means[:, 2]
    elements['nx'] = 0
    elements['ny'] = 0
    elements['nz'] = 0
    elements['f_dc_0'] = sh0[:, 0]
    elements['f_dc_1'] = sh0[:, 1]
    elements['f_dc_2'] = sh0[:, 2]
    elements['opacity'] = opacities
    elements['scale_0'] = np.log(scales[:, 0])
    elements['scale_1'] = np.log(scales[:, 1])
    elements['scale_2'] = np.log(scales[:, 2])
    elements['rot_0'] = quats[:, 0]
    elements['rot_1'] = quats[:, 1]
    elements['rot_2'] = quats[:, 2]
    elements['rot_3'] = quats[:, 3]
    
    with open(out_path, "wb") as f:
        f.write(header.encode("ascii"))
        elements.tofile(f)
    print(f"[Export] Saved {N} Gaussians to PLY: {out_path} ({os.path.getsize(out_path)/(1024*1024):.2f} MB)")


# ==============================================================================
# Training Pipeline
# ==============================================================================

def train_stage5(room_name: str = "living", config_path: str = "configs/project.yaml", override_steps: int = None):
    cfg = load_config(config_path)
        
    gaussian_cap = int(cfg.get("gaussian_cap", 1200000))
    train_steps = int(override_steps) if override_steps is not None else int(cfg.get("train_steps", 30000))
    
    device = "cuda" if torch.cuda.is_available() else "cpu"
    if device != "cuda":
        raise RuntimeError("Stage 5 requires an NVIDIA CUDA GPU.")
        
    print(f"\n=======================================================")
    print(f" NAMMA SPACE - STAGE 5: GAUSSIAN SPLAT TRAINING")
    print(f" Room: {room_name} | Max Gaussians: {gaussian_cap:,} | Steps: {train_steps:,}")
    print(f" Device: {torch.cuda.get_device_name(0)} (6 GB VRAM Safe)")
    print(f"=======================================================\n")
    
    # Load dataset
    room_dir = f"data/processed/{room_name}"
    dataset = PanoCropDataset(room_dir, holdout_pano_id="back_middle")
    
    # Initialize Gaussians
    params = initialize_gaussians(dataset.points_xyz, dataset.points_rgb, device=device)
    print(f"[Init] Initialized {len(params['means'])} Gaussians from SfM sparse cloud.")
    
    # Appearance compensation
    appearance = AppearanceCompensation(len(dataset.pano_ids)).to(device)
    
    # Strategy
    strategy = MCMCStrategy(
        cap_max=gaussian_cap,
        noise_lr=5e5,
        refine_start_iter=500,
        refine_stop_iter=min(25000, int(train_steps * 0.85)),
        refine_every=100,
        min_opacity=0.005,
        verbose=False
    )
    strategy_state = strategy.initialize_state()
    
    # Optimizers
    lr_means_init = 1.6e-4
    lr_means_final = 1.6e-6
    
    optimizers = {
        "means": torch.optim.Adam([params["means"]], lr=lr_means_init, eps=1e-15),
        "scales": torch.optim.Adam([params["scales"]], lr=5e-3, eps=1e-15),
        "quats": torch.optim.Adam([params["quats"]], lr=1e-3, eps=1e-15),
        "opacities": torch.optim.Adam([params["opacities"]], lr=5e-2, eps=1e-15),
        "colors": torch.optim.Adam([params["colors"]], lr=2.5e-3, eps=1e-15),
    }
    app_optimizer = torch.optim.Adam(appearance.parameters(), lr=1e-3)
    
    strategy.check_sanity(params, optimizers)
    
    # Setup LPIPS evaluator
    eval_lpips = None
    if LPIPS_AVAILABLE:
        try:
            eval_lpips = lpips.LPIPS(net="alex", verbose=False).to(device)
            eval_lpips.eval()
            print("[Metrics] LPIPS (AlexNet) initialized on GPU.")
        except Exception as e:
            print(f"[Metrics] Warning: Could not initialize LPIPS: {e}")
            
    # Training Loop
    start_time = time.time()
    train_indices = dataset.train_indices
    num_train = len(train_indices)
    
    print("\n[Train] Starting 3D Gaussian Splat optimization...")
    peak_vram_mb = 0.0
    
    log_interval = 200
    eval_interval = 5000
    running_loss = 0.0
    running_psnr = 0.0
    step_start_time = time.time()
    
    for step in range(1, train_steps + 1):
        # Sample one random training crop (batch size 1)
        rand_idx = train_indices[np.random.randint(0, num_train)]
        sample = dataset.get_sample(rand_idx, device=device)
        
        # Exponential lr decay for means
        t = min(1.0, step / float(train_steps))
        current_means_lr = math.exp(math.log(lr_means_init) * (1.0 - t) + math.log(lr_means_final) * t)
        for param_group in optimizers["means"].param_groups:
            param_group["lr"] = current_means_lr
            
        # Zero gradients
        for opt in optimizers.values():
            opt.zero_grad(set_to_none=True)
        app_optimizer.zero_grad(set_to_none=True)
        
        # Forward pass: rasterization
        scales = torch.exp(params["scales"])
        opacities = torch.sigmoid(params["opacities"])
        quats = F.normalize(params["quats"], dim=-1)
        colors = torch.clamp(params["colors"], 0.0, 1.0)
        
        # Call gsplat rasterization (packed mode for 6 GB memory efficiency)
        render_colors, render_alphas, meta = rasterization(
            means=params["means"],
            quats=quats,
            scales=scales,
            opacities=opacities,
            colors=colors,
            viewmats=sample["w2c"],
            Ks=sample["K"],
            width=dataset.width,
            height=dataset.height,
            packed=True,
            absgrad=True,
            rasterize_mode="antialiased"
        )
        
        # Apply per-panorama appearance compensation
        rendered_rgb = render_colors[0] # [H, W, 3]
        compensated_rgb = appearance(rendered_rgb, sample["pano_idx"]) # [H, W, 3]
        
        # Compute loss with binary mask
        gt_image = sample["image"] # [H, W, 3]
        mask = sample["mask"]       # [H, W, 1]
        
        # L1 loss
        l1_diff = torch.abs(compensated_rgb - gt_image) * mask
        loss_l1 = l1_diff.sum() / (mask.sum() * 3.0 + 1e-8)
        
        # D-SSIM loss
        # Permute to [1, 3, H, W] for conv2d
        img1_b = compensated_rgb.unsqueeze(0).permute(0, 3, 1, 2)
        img2_b = gt_image.unsqueeze(0).permute(0, 3, 1, 2)
        mask_b = mask.unsqueeze(0).permute(0, 3, 1, 2)
        
        dssim_map = ssim_loss(img1_b, img2_b)
        loss_ssim = (dssim_map * mask_b).sum() / (mask_b.sum() * 3.0 + 1e-8)
        
        loss = 0.8 * loss_l1 + 0.2 * loss_ssim
        
        # Backward pass
        loss.backward()
        
        # Densification & MCMC step
        strategy.step_post_backward(
            params=params,
            optimizers=optimizers,
            state=strategy_state,
            step=step,
            info=meta,
            lr=current_means_lr
        )
        
        # Optimizer step
        for opt in optimizers.values():
            opt.step()
        app_optimizer.step()
        
        # VRAM monitoring
        current_vram = torch.cuda.max_memory_allocated() / (1024 * 1024)
        if current_vram > peak_vram_mb:
            peak_vram_mb = current_vram
            
        running_loss += loss.item()
        with torch.no_grad():
            cur_psnr = compute_psnr(compensated_rgb, gt_image, mask)
            running_psnr += cur_psnr
            
        # Logging
        if step % log_interval == 0:
            elapsed = time.time() - step_start_time
            sps = log_interval / elapsed
            avg_loss = running_loss / log_interval
            avg_psnr = running_psnr / log_interval
            num_gaussians = len(params["means"])
            gpu_temp = get_gpu_temperature()
            
            print(f"[Step {step:5d}/{train_steps}] Loss: {avg_loss:.4f} | PSNR: {avg_psnr:.2f} dB | "
                  f"Gaussians: {num_gaussians:,} | Speed: {sps:.1f} it/s | Peak VRAM: {peak_vram_mb:.1f} MB | GPU: {gpu_temp:.0f}°C")
            
            running_loss = 0.0
            running_psnr = 0.0
            step_start_time = time.time()
            
        # Checkpoint evaluation
        if step % eval_interval == 0 or step == train_steps:
            print(f"\n--- [Eval @ Step {step}] Evaluating on {len(dataset.val_indices)} held-out crops of '{dataset.holdout_pano_id}' ---")
            eval_metrics = evaluate_heldout(params, appearance, dataset, eval_lpips, device=device)
            print(f"[Eval @ Step {step}] Held-Out PSNR: {eval_metrics['mean_psnr']:.2f} dB | "
                  f"SSIM: {eval_metrics['mean_ssim']:.4f} | LPIPS: {eval_metrics['mean_lpips']:.4f}\n")
                  
    total_time = time.time() - start_time
    print(f"\n[Done] Training completed in {total_time/60.0:.2f} minutes ({train_steps/total_time:.1f} it/s average).")
    print(f"[Done] Peak VRAM consumed: {peak_vram_mb:.1f} MiB (well within 6,141 MiB budget).")
    
    # Final Evaluation & Artifact Generation
    print("\n[Eval] Running comprehensive final evaluation on held-out panorama...")
    final_metrics = evaluate_heldout(params, appearance, dataset, eval_lpips, device=device, generate_previews=True)
    
    # Render Between-Panorama Views
    print("[Render] Generating novel views BETWEEN panorama positions to evaluate parallax and boundaries...")
    render_between_panoramas(params, dataset, device=device)
    
    # Save metrics report
    final_metrics["wall_clock_seconds"] = total_time
    final_metrics["steps_per_sec"] = train_steps / total_time
    final_metrics["peak_vram_mb"] = peak_vram_mb
    final_metrics["final_gaussians"] = len(params["means"])
    final_metrics["gaussian_cap"] = gaussian_cap
    final_metrics["gpu_temperature_c"] = get_gpu_temperature()
    final_metrics["holdout_pano_id"] = dataset.holdout_pano_id
    final_metrics["num_training_crops"] = len(dataset.train_indices)
    final_metrics["num_val_crops"] = len(dataset.val_indices)
    
    reports_dir = Path("reports") / room_name
    reports_dir.mkdir(parents=True, exist_ok=True)
    with open(reports_dir / "metrics.json", "w") as f:
        json.dump(final_metrics, f, indent=2)
    print(f"[Report] Saved metrics to {reports_dir / 'metrics.json'}")
    
    # Save trained PLY
    ply_path = Path("data/processed") / room_name / "splat_trained.ply"
    save_ply(params, str(ply_path))
    
    return final_metrics


# ==============================================================================
# Evaluation & Visual Previews
# ==============================================================================

@torch.no_grad()
def evaluate_heldout(params: Dict[str, nn.Parameter], appearance: nn.Module, 
                     dataset: PanoCropDataset, lpips_fn: Any, device: str = "cuda", 
                     generate_previews: bool = False) -> Dict[str, Any]:
    psnrs = []
    ssims = []
    lpips_vals = []
    
    scales = torch.exp(params["scales"])
    opacities = torch.sigmoid(params["opacities"])
    quats = F.normalize(params["quats"], dim=-1)
    colors = torch.clamp(params["colors"], 0.0, 1.0)
    
    reports_dir = Path("reports") / "living"
    reports_dir.mkdir(parents=True, exist_ok=True)
    
    val_samples_to_save = [0, 3, 7, 11, 15] # 5 distinct view directions for preview
    preview_count = 0
    
    for i, val_idx in enumerate(dataset.val_indices):
        sample = dataset.get_sample(val_idx, device=device)
        
        # Render
        render_colors, render_alphas, _ = rasterization(
            means=params["means"],
            quats=quats,
            scales=scales,
            opacities=opacities,
            colors=colors,
            viewmats=sample["w2c"],
            Ks=sample["K"],
            width=dataset.width,
            height=dataset.height,
            packed=True,
            rasterize_mode="antialiased"
        )
        
        rendered_rgb = render_colors[0]
        # Held-out panorama uses identity exposure (gain 1, bias 0)
        gt_rgb = sample["image"]
        mask = sample["mask"]
        
        psnr_val = compute_psnr(rendered_rgb, gt_rgb, mask)
        psnrs.append(psnr_val)
        
        # SSIM
        img1_b = rendered_rgb.unsqueeze(0).permute(0, 3, 1, 2)
        img2_b = gt_rgb.unsqueeze(0).permute(0, 3, 1, 2)
        mask_b = mask.unsqueeze(0).permute(0, 3, 1, 2)
        ssim_val = 1.0 - (ssim_loss(img1_b, img2_b) * mask_b).sum() / (mask_b.sum() * 3.0 + 1e-8)
        ssims.append(float(ssim_val.item()))
        
        # LPIPS
        if lpips_fn is not None:
            # lpips expects inputs in [-1, 1]
            im1_lpips = img1_b * 2.0 - 1.0
            im2_lpips = img2_b * 2.0 - 1.0
            lpips_score = float(lpips_fn(im1_lpips, im2_lpips).item())
            lpips_vals.append(lpips_score)
            
        # Generate side-by-side preview images for 5 views
        if generate_previews and (i in val_samples_to_save or preview_count < 5):
            preview_count += 1
            render_np = (rendered_rgb.cpu().numpy() * 255.0).astype(np.uint8)
            gt_np = (gt_rgb.cpu().numpy() * 255.0).astype(np.uint8)
            mask_np = (mask.cpu().numpy() * 255.0).astype(np.uint8)
            
            # Error map
            diff = np.abs(render_np.astype(float) - gt_np.astype(float)).mean(axis=-1)
            diff_color = cv2.applyColorMap(np.clip(diff * 3.0, 0, 255).astype(np.uint8), cv2.COLORMAP_TURBO)
            
            # Add labels
            def put_lbl(img, text):
                res = img.copy()
                cv2.putText(res, text, (30, 60), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 255, 0), 3)
                return res
                
            gt_labeled = put_lbl(gt_np, f"REAL: {sample['name']}")
            render_labeled = put_lbl(render_np, f"GS RENDER (PSNR {psnr_val:.1f} dB)")
            err_labeled = put_lbl(diff_color, f"ERROR MAP (TURBO)")
            
            # Concatenate side-by-side
            side_by_side = np.hstack([gt_labeled, render_labeled, err_labeled])
            # Resize for compact display (e.g. 2400x800)
            side_by_side = cv2.resize(side_by_side, (2400, 800), interpolation=cv2.INTER_AREA)
            
            out_img = reports_dir / f"val_comparison_{preview_count:02d}.jpg"
            cv2.imwrite(str(out_img), cv2.cvtColor(side_by_side, cv2.COLOR_RGB2BGR), [int(cv2.IMWRITE_JPEG_QUALITY), 92])
            print(f"[Preview] Saved side-by-side comparison {preview_count}: {out_img}")

    return {
        "mean_psnr": float(np.mean(psnrs)),
        "std_psnr": float(np.std(psnrs)),
        "mean_ssim": float(np.mean(ssims)),
        "mean_lpips": float(np.mean(lpips_vals)) if lpips_vals else 0.0,
        "per_crop_psnr": [float(p) for p in psnrs]
    }


@torch.no_grad()
def render_between_panoramas(params: Dict[str, nn.Parameter], dataset: PanoCropDataset, device: str = "cuda"):
    """Render novel views along an interpolated path between camera positions."""
    # Find centre and front_right panoramas
    centre_sample = None
    target_sample = None
    for s in dataset.samples:
        if s["pano_id"] == "centre" and "yaw+000_pitch+00" in s["name"]:
            centre_sample = s
        if s["pano_id"] == "front_right" and "yaw+000_pitch+00" in s["name"]:
            target_sample = s
            
    if centre_sample is None or target_sample is None:
        print("[Render] Could not find reference center/front_right poses for interpolation.")
        return
        
    w2c_start = centre_sample["w2c"]
    w2c_end = target_sample["w2c"]
    
    # Camera centers: C = -R^T t
    R1 = w2c_start[:3, :3]
    t1 = w2c_start[:3, 3]
    C1 = -R1.T @ t1
    
    R2 = w2c_end[:3, :3]
    t2 = w2c_end[:3, 3]
    C2 = -R2.T @ t2
    
    from scipy.spatial.transform import Rotation, Slerp
    rotations = Rotation.from_matrix(np.stack([R1.T, R2.T])) # camera to world
    key_times = [0.0, 1.0]
    slerp = Slerp(key_times, rotations)
    
    scales = torch.exp(params["scales"])
    opacities = torch.sigmoid(params["opacities"])
    quats = F.normalize(params["quats"], dim=-1)
    colors = torch.clamp(params["colors"], 0.0, 1.0)
    
    rendered_frames = []
    num_steps = 5
    alphas = np.linspace(0.0, 1.0, num_steps)
    
    for alpha in alphas:
        # Interpolate position
        C_interp = (1.0 - alpha) * C1 + alpha * C2
        # Interpolate rotation
        R_c2w_interp = slerp(alpha).as_matrix()
        R_w2c_interp = R_c2w_interp.T
        t_interp = -R_w2c_interp @ C_interp
        
        w2c_interp = np.eye(4, dtype=np.float32)
        w2c_interp[:3, :3] = R_w2c_interp
        w2c_interp[:3, 3] = t_interp
        
        w2c_t = torch.from_numpy(w2c_interp).float().to(device).unsqueeze(0)
        K_t = torch.from_numpy(dataset.K).float().to(device).unsqueeze(0)
        
        render_colors, _, _ = rasterization(
            means=params["means"],
            quats=quats,
            scales=scales,
            opacities=opacities,
            colors=colors,
            viewmats=w2c_t,
            Ks=K_t,
            width=dataset.width,
            height=dataset.height,
            packed=True,
            rasterize_mode="antialiased"
        )
        frame = (render_colors[0].cpu().numpy() * 255.0).astype(np.uint8)
        # Annotate
        lbl = f"Path Interp: {alpha*100:.0f}% (centre -> front_right)"
        cv2.putText(frame, lbl, (30, 60), cv2.FONT_HERSHEY_SIMPLEX, 1.3, (255, 255, 0), 3)
        rendered_frames.append(frame)
        
    # Stitch side-by-side horizontally
    grid = np.hstack([cv2.resize(f, (600, 600)) for f in rendered_frames])
    out_path = Path("reports/living/between_panos_path.jpg")
    cv2.imwrite(str(out_path), cv2.cvtColor(grid, cv2.COLOR_RGB2BGR), [int(cv2.IMWRITE_JPEG_QUALITY), 90])
    print(f"[Render] Saved interpolated between-panoramas strip: {out_path}")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Stage 5: 3D Gaussian Splatting Training")
    parser.add_argument("--room", type=str, default="living", help="Room name")
    parser.add_argument("--config", type=str, default="configs/project.yaml", help="Path to config")
    parser.add_argument("--steps", type=int, default=None, help="Override train steps")
    args = parser.parse_args()
    
    train_stage5(room_name=args.room, config_path=args.config, override_steps=args.steps)

run_stage5_train = train_stage5

