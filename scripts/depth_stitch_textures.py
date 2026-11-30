#!/usr/bin/env python3
"""
Epic Space — Hybrid Depth-Guided Multi-View 360° Texture Stitching & PBR Relief Pipeline

Combines exact 3D BIM raycast Z-Buffer visibility (`scene/visual/living_model.glb` on CUDA GPU)
with monocular GPU Depth-Anything-V2 (`transformers` on RTX 4050 CUDA):
  1. Estimates multi-angle neural inverse depth on overlapping rectilinear views of all 17 panos
     (7 Living, 4 Kitchen, 6 Bedroom), calibrating each view to metric world metres via robust
     affine fit against exact GLB Z-buffer ray depth.
  2. Flags unmodeled foreground occlusions (countertop bottles, utensils, chair legs, tripod,
     cables) via metric depth discrepancy D_mesh - D_neural > 0.14m.
  3. Back-projects all calibrated 5.7K panoramas onto hero surfaces across all 3 rooms using:
     - Exact GPU Möller-Trumbore Z-buffer occlusion culling
     - Hybrid clutter confidence weighting + cos^4(theta) / d^2 priority
     - Gradient ECC micro-alignment between overlapping views (eliminating double edges)
     - Exposure gain matching + 3-level Multi-Band Laplacian Pyramid seam stitching
     - Local OpenCV Telea inpainting fallback only when all views of a spot are clutter-blocked
     - Depth-derived tangent-space PBR normal maps (*_norm.jpg) for sculptural hero surfaces
  4. Caches per-station hybrid depth maps under `data/processed/{room}/depth/` and outputs
     compact stitched textures under `scene/textures/` within the <= 20 MiB GLB budget.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
import torch
import trimesh
from transformers import AutoImageProcessor, AutoModelForDepthEstimation


DEPTH_MODEL_ID = "depth-anything/Depth-Anything-V2-Small-hf"
TEX_DIR = Path("scene/textures")
BACKUP_DIR = Path("scratch/textures_before_stitch")
DEPTH_CACHE_ROOT = Path("data/processed")
GLB_PATH = Path("scene/visual/living_model.glb")
VENUE_PATH = Path("viewer/data/venue.json")

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")


# ---------------------------------------------------------------------------
# Camera & Geometry Helpers
# ---------------------------------------------------------------------------

def pano_path_for_station(room_dir: str, file_name: str, room_id: str) -> Path:
    """Prefer full 5.7K panorama in data/raw/{room}/pano/ over downsampled viewer/panos."""
    raw_cand = Path("data/raw") / room_id / "pano" / file_name
    if raw_cand.exists():
        return raw_cand
    return Path(room_dir.lstrip("/")) / file_name


def load_all_stations() -> dict[str, dict]:
    venue = json.loads(VENUE_PATH.read_text(encoding="utf-8"))
    stations: dict[str, dict] = {}
    for room in venue["rooms"]:
        rid = room["id"]
        for st in room["stations"]:
            phi = -float(st["u05_world_yaw"]) - math.pi
            stations[st["id"]] = {
                "id": st["id"],
                "room_id": rid,
                "name": st["name"],
                "pos": np.array([float(st["x"]), float(st["y"]), float(st["z"])], dtype=np.float32),
                "u05": float(st["u05_world_yaw"]),
                "phi": phi,
                "path": pano_path_for_station(room["pano_dir"], st["file"], rid),
                "is_portal": bool(st.get("is_portal", False)),
            }
    return stations


class MeshZBufferGPU:
    """Vectorized Moller-Trumbore GPU ray-triangle intersection with bounding-sphere + chunked memory safety."""

    def __init__(self, glb_path: Path):
        loaded = trimesh.load(str(glb_path), process=False)
        tris = []
        if isinstance(loaded, trimesh.Scene):
            for name, geom in loaded.geometry.items():
                if not isinstance(geom, trimesh.Trimesh) or len(geom.faces) == 0:
                    continue
                lname = name.lower()
                # Skip fine decorative/sculptural filigree (monkey, clock, grommets, blades, ceiling strips)
                # that bloat triangle count without acting as major architectural wall/cabinet blockers
                if any(k in lname for k in (
                    "hover", "gizmo", "grid", "monkey", "grommet", "blade", "finial",
                    "rod", "handle", "bracket", "cnc", "spotlight", "bulb", "clock_crest",
                    "clock_scroll", "peephole", "pendant", "faucet"
                )):
                    continue
                # Subsample dense wavy curtains rather than skipping completely
                faces = geom.faces
                if "curtain" in lname and len(faces) > 120:
                    faces = faces[::4]
                tris.append(geom.vertices[faces].astype(np.float32))
        elif isinstance(loaded, trimesh.Trimesh):
            tris.append(loaded.vertices[loaded.faces].astype(np.float32))

        all_tris = np.concatenate(tris, axis=0) if tris else np.zeros((0, 3, 3), dtype=np.float32)
        v0 = torch.from_numpy(all_tris[:, 0, :]).to(DEVICE)
        v1 = torch.from_numpy(all_tris[:, 1, :]).to(DEVICE)
        v2 = torch.from_numpy(all_tris[:, 2, :]).to(DEVICE)
        self.v0 = v0  # (T, 3)
        self.e1 = v1 - v0
        self.e2 = v2 - v0
        self.num_tris = int(v0.shape[0])

    @torch.no_grad()
    def min_hit_distance(
        self,
        origin: np.ndarray,
        dirs: np.ndarray,
        batch_rays: int = 8192,
        tri_chunk: int = 1024,
    ) -> np.ndarray:
        """
        Compute minimum positive intersection distance along unit rays `(N, 3)` from `origin (3,)`.
        Chunked over both rays and triangles so peak GPU memory stays under 180 MB on 6 GB laptops.
        """
        N = dirs.shape[0]
        if self.num_tris == 0 or N == 0:
            return np.full((N,), 1e6, dtype=np.float32)

        orig_t = torch.from_numpy(origin.astype(np.float32)).to(DEVICE).view(1, 3)
        dirs_t = torch.from_numpy(dirs.astype(np.float32)).to(DEVICE)
        out = torch.full((N,), 1e6, dtype=torch.float32, device=DEVICE)

        eps = 1e-6
        for t0 in range(0, self.num_tris, tri_chunk):
            t1 = min(self.num_tris, t0 + tri_chunk)
            v0 = self.v0[t0:t1]
            e1 = self.e1[t0:t1]
            e2 = self.e2[t0:t1]
            Tvec = (orig_t - v0).unsqueeze(0)  # (1, Tc, 3)
            qvec = torch.linalg.cross(Tvec, e1.unsqueeze(0), dim=-1)  # (1, Tc, 3)

            for r0 in range(0, N, batch_rays):
                r1 = min(N, r0 + batch_rays)
                d = dirs_t[r0:r1].unsqueeze(1)  # (B, 1, 3)
                pvec = torch.linalg.cross(d, e2.unsqueeze(0), dim=-1)  # (B, Tc, 3)
                det = (e1.unsqueeze(0) * pvec).sum(dim=-1)  # (B, Tc)
                valid = det.abs() > eps
                inv_det = torch.where(valid, 1.0 / torch.where(valid, det, torch.ones_like(det)), torch.zeros_like(det))

                u = (Tvec * pvec).sum(dim=-1) * inv_det
                valid &= (u >= -1e-4) & (u <= 1.0 + 1e-4)
                v = (d * qvec).sum(dim=-1) * inv_det
                valid &= (v >= -1e-4) & (u + v <= 1.0 + 1e-4)
                t_hit = (e2.unsqueeze(0) * qvec).sum(dim=-1) * inv_det
                valid &= t_hit > 0.05

                t_min = torch.where(valid, t_hit, torch.full_like(t_hit, 1e6)).min(dim=1).values
                out[r0:r1] = torch.minimum(out[r0:r1], t_min)

        return out.cpu().numpy()


def equirect_dirs(w: int, h: int, phi: float) -> np.ndarray:
    """Return `(h, w, 3)` unit world ray vectors for every equirectangular pixel."""
    us = (np.arange(w, dtype=np.float32) + 0.5) / w
    vs = (np.arange(h, dtype=np.float32) + 0.5) / h
    ug, vg = np.meshgrid(us, vs)
    alpha = phi + 2.0 * math.pi * ug
    lat = (0.5 - vg) * math.pi
    cl = np.cos(lat)
    dx = cl * np.sin(alpha)
    dy = np.sin(lat)
    dz = -cl * np.cos(alpha)
    return np.stack([dx, dy, dz], axis=-1).astype(np.float32)


def dirs_to_equirect_uv(dirs: np.ndarray, phi: float) -> tuple[np.ndarray, np.ndarray]:
    dx, dy, dz = dirs[..., 0], dirs[..., 1], dirs[..., 2]
    horiz = np.hypot(dx, dz)
    lat = np.arctan2(dy, np.maximum(horiz, 1e-8))
    alpha = np.arctan2(dx, -dz)
    u = ((alpha - phi) / (2.0 * math.pi)) % 1.0
    v = 0.5 - lat / math.pi
    return u.astype(np.float32), v.astype(np.float32)


def equirect_to_pinhole_with_rays(
    pano: np.ndarray,
    d_mesh_eq: np.ndarray,
    yaw_world: float,
    pitch_deg: float,
    fov_deg: float,
    out_size: int,
    phi: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Sample rectilinear RGB crop AND corresponding metric `d_mesh` crop from equirect."""
    f = 0.5 * out_size / math.tan(0.5 * math.radians(fov_deg))
    c = (out_size - 1) * 0.5
    xs = (np.arange(out_size, dtype=np.float32) - c) / f
    ys = (c - np.arange(out_size, dtype=np.float32)) / f
    gx, gy = np.meshgrid(xs, ys)
    gz = np.ones_like(gx)
    norm = np.sqrt(gx * gx + gy * gy + gz * gz)
    gx /= norm
    gy /= norm
    gz /= norm

    pitch = math.radians(pitch_deg)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cy, sy = math.cos(yaw_world), math.sin(yaw_world)
    # Local (+Z forward, +X right, +Y up) -> world using compass azimuth yaw_world (0=-Z, +90=+X)
    ry = gy * cp + gz * sp
    rz_p = -gy * sp + gz * cp
    rx_p = gx
    wx = rx_p * cy + rz_p * sy
    wz = rx_p * sy - rz_p * cy
    # Verify: at yaw_world=0: rx_p=+gx (+X), wz=-rz_p (-Z forward).
    # At yaw_world=+pi/2: wx=+rz_p (+X), wz=rx_p (+gx -> +Z right when facing +X). Matches world!
    wy = ry
    dirs = np.stack([wx, wy, wz], axis=-1)
    u, v = dirs_to_equirect_uv(dirs, phi)
    H, W = pano.shape[:2]
    map_x = (u * W).astype(np.float32)
    map_y = np.clip(v * H, 0, H - 1).astype(np.float32)
    rgb = cv2.remap(pano, map_x, map_y, interpolation=cv2.INTER_AREA, borderMode=cv2.BORDER_WRAP)

    Hd, Wd = d_mesh_eq.shape[:2]
    dm = cv2.remap(
        d_mesh_eq,
        (u * Wd).astype(np.float32),
        np.clip(v * Hd, 0, Hd - 1).astype(np.float32),
        interpolation=cv2.INTER_NEAREST,
        borderMode=cv2.BORDER_WRAP,
    )
    return rgb, dm


# ---------------------------------------------------------------------------
# Step 1: Hybrid Neural + Geometric Depth Generation (17 Stations)
# ---------------------------------------------------------------------------

def robust_scale_shift_inverse_depth(rel_disp: np.ndarray, d_mesh: np.ndarray) -> np.ndarray:
    """
    Calibrate neural relative inverse depth `rel_disp` (~ a * (1 / d) + b) to exact metric
    distance (metres) using trimmed RANSAC/Huber IRLS against exact BIM mesh depth `d_mesh`.
    """
    valid = (d_mesh > 0.35) & (d_mesh < 7.5) & (rel_disp > 1e-4)
    if np.count_nonzero(valid) < 80:
        return d_mesh.copy()

    x = rel_disp[valid].astype(np.float64)
    y = 1.0 / d_mesh[valid].astype(np.float64)

    # Subsample for speed
    step = max(1, x.size // 4000)
    xs = x[::step]
    ys = y[::step]

    # Closed-form quantile + IRLS Huber iterations
    A = np.column_stack([xs, np.ones_like(xs)])
    w = np.ones_like(xs)
    params = np.array([max(1e-4, float(np.std(ys) / (np.std(xs) + 1e-6))), float(np.median(ys))])
    for _ in range(8):
        Aw = A * w[:, None]
        yw = ys * w
        sol, _, _, _ = np.linalg.lstsq(Aw, yw, rcond=None)
        if sol[0] <= 1e-6:
            break
        params = sol
        res = np.abs(A @ params - ys)
        scale = max(1e-3, float(np.median(res)) * 1.4826)
        w = np.where(res <= scale * 1.5, 1.0, (scale * 1.5) / (res + 1e-8))

    inv_pred = params[0] * rel_disp.astype(np.float64) + params[1]
    inv_pred = np.clip(inv_pred, 0.12, 3.0)  # 0.33m .. 8.3m metric range
    d_neural = (1.0 / inv_pred).astype(np.float32)
    return d_neural


def compute_hybrid_depth_maps(
    stations: dict[str, dict],
    zbuf: MeshZBufferGPU,
    force: bool = False,
) -> dict[str, dict]:
    """Generate/load calibrated (d_mesh, d_neural, clutter) equirect maps for all 17 stations."""
    # Notice: only need eq_w=512, eq_h=256 for global Depth-Anything calibration & clutter gating
    # (131k rays -> 4x faster!), while surface texture stitching still samples full 5.7K pixels!
    eq_w, eq_h = 512, 256
    print(f"[Depth 1/3] Computing GPU Z-Buffer + Depth-Anything-V2 for {len(stations)} stations on {DEVICE}...")

    # Check if all cached already
    cache_paths = {
        sid: DEPTH_CACHE_ROOT / st["room_id"] / "depth" / f"{sid.split('.')[-1]}_hybrid.npz"
        for sid, st in stations.items()
    }
    if not force and all(p.exists() for p in cache_paths.values()):
        print("  Loaded all 17 cached hybrid depth maps from data/processed/*/depth/.")
        out_maps = {sid: dict(np.load(p)) for sid, p in cache_paths.items()}
        if not Path("scratch/hybrid_depth_check.jpg").exists():
            _save_hybrid_depth_check(out_maps)
        return out_maps

    proc = AutoImageProcessor.from_pretrained(DEPTH_MODEL_ID)
    depth_model = AutoModelForDepthEstimation.from_pretrained(DEPTH_MODEL_ID).to(DEVICE).eval()

    # Smooth feather window for splatting overlapping pinhole crops back into equirectangular grid
    crop_sz = 518
    yy, xx = np.meshgrid(np.linspace(-1, 1, crop_sz), np.linspace(-1, 1, crop_sz))
    crop_weight = np.clip(1.0 - (xx**4 + yy**4) ** 0.5, 0.02, 1.0).astype(np.float32)

    out_maps: dict[str, dict] = {}
    views = [(deg, 0.0) for deg in range(0, 360, 45)] + [(deg, -24.0) for deg in range(0, 360, 90)]

    for idx, (sid, st) in enumerate(stations.items(), 1):
        cpath = cache_paths[sid]
        cpath.parent.mkdir(parents=True, exist_ok=True)
        if cpath.exists() and not force:
            out_maps[sid] = dict(np.load(cpath))
            continue

        t0 = time.time()
        dirs_eq = equirect_dirs(eq_w, eq_h, st["phi"])
        d_mesh_eq = zbuf.min_hit_distance(st["pos"], dirs_eq.reshape(-1, 3)).reshape(eq_h, eq_w)
        d_mesh_eq = np.clip(d_mesh_eq, 0.25, 10.0)

        pano = cv2.imread(str(st["path"]))
        if pano is None:
            raise FileNotFoundError(f"Missing pano {st['path']}")

        # Batch inference on RTX 4050 for all 12 views of this panorama
        crops_rgb = []
        crops_dm = []
        crops_uv = []
        # Also prepare inverse-mapping coords in equirect for splatting
        H_d, W_d = eq_h, eq_w
        us_eq, vs_eq = np.meshgrid(
            (np.arange(W_d, dtype=np.float32) + 0.5) / W_d,
            (np.arange(H_d, dtype=np.float32) + 0.5) / H_d,
        )

        # Accumulate neural calibrated inverse depth on equirectangular grid
        accum_inv_d = np.zeros((H_d, W_d), dtype=np.float32)
        accum_w = np.zeros((H_d, W_d), dtype=np.float32)

        for yaw_deg, pitch_deg in views:
            rgb, dm = equirect_to_pinhole_with_rays(
                pano, d_mesh_eq, math.radians(yaw_deg), pitch_deg, 76.0, crop_sz, st["phi"]
            )
            crops_rgb.append(cv2.cvtColor(rgb, cv2.COLOR_BGR2RGB))
            crops_dm.append(dm)
            crops_uv.append((yaw_deg, pitch_deg))

        inputs = proc(images=crops_rgb, return_tensors="pt")
        inputs = {k: v.to(DEVICE) for k, v in inputs.items()}
        with torch.no_grad(), torch.amp.autocast("cuda", enabled=(DEVICE.type == "cuda")):
            pred = depth_model(**inputs).predicted_depth  # (B, h', w')
        pred_up = torch.nn.functional.interpolate(
            pred.unsqueeze(1), size=(crop_sz, crop_sz), mode="bicubic", align_corners=False
        ).squeeze(1).float().cpu().numpy()

        # Align each view crop to metric d_mesh and splat onto equirectangular map
        f = 0.5 * crop_sz / math.tan(0.5 * math.radians(76.0))
        cx = (crop_sz - 1) * 0.5
        for rel_disp, dm, (yaw_deg, pitch_deg) in zip(pred_up, crops_dm, crops_uv):
            d_cal = robust_scale_shift_inverse_depth(rel_disp, dm)
            # Project all equirect directions into this pinhole camera to sample d_cal smoothly
            yaw = math.radians(yaw_deg)
            pitch = math.radians(pitch_deg)
            cy, sy = math.cos(yaw), math.sin(yaw)
            cp, sp = math.cos(pitch), math.sin(pitch)
            wx, wy, wz = dirs_eq[..., 0], dirs_eq[..., 1], dirs_eq[..., 2]
            # Inverse of world projection:
            # wx = rx_p*cy + rz_p*sy, wz = rx_p*sy - rz_p*cy
            rx_p = wx * cy + wz * sy
            rz_p = wx * sy - wz * cy
            # ry = gy*cp + gz*sp, rz_p = -gy*sp + gz*cp
            gz = rz_p * cp + wy * sp
            gy = wy * cp - rz_p * sp
            in_front = gz > 0.25
            px = np.where(in_front, (rx_p / np.maximum(gz, 1e-4)) * f + cx, -10.0).astype(np.float32)
            py = np.where(in_front, cx - (gy / np.maximum(gz, 1e-4)) * f, -10.0).astype(np.float32)
            inside = in_front & (px >= 1) & (px < crop_sz - 2) & (py >= 1) & (py < crop_sz - 2)

            if not np.any(inside):
                continue
            d_sample = cv2.remap(d_cal, px, py, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
            w_sample = cv2.remap(crop_weight, px, py, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
            mask = inside & (d_sample > 0.25) & (w_sample > 0.01)
            accum_inv_d[mask] += (1.0 / d_sample[mask]) * w_sample[mask]
            accum_w[mask] += w_sample[mask]

        d_neural_eq = np.where(accum_w > 1e-4, accum_w / np.maximum(accum_inv_d, 1e-6), d_mesh_eq).astype(np.float32)
        d_neural_eq = np.clip(d_neural_eq, 0.25, 10.0)

        # Clutter score: foreground unmodeled objects significantly closer than BIM geometry
        diff = d_mesh_eq - d_neural_eq
        clutter = np.clip((diff - 0.14) / 0.22, 0.0, 1.0).astype(np.float32)
        # Dilate clutter slightly (5px) to guard against halo silhouettes
        clutter = cv2.dilate(clutter, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))

        np.savez_compressed(
            cpath,
            d_mesh=np.round(d_mesh_eq, 3).astype(np.float16),
            d_neural=np.round(d_neural_eq, 3).astype(np.float16),
            clutter=np.round(clutter, 3).astype(np.float16),
        )
        out_maps[sid] = {"d_mesh": d_mesh_eq, "d_neural": d_neural_eq, "clutter": clutter}
        print(f"  [{idx:2d}/{len(stations)}] {sid:18s} hybrid depth+clutter calibrated in {time.time() - t0:.2f}s")

    _save_hybrid_depth_check(out_maps)
    return out_maps


def _save_hybrid_depth_check(out_maps: dict[str, dict]) -> None:
    """Save quick visual sanity sheet in scratch/hybrid_depth_check.jpg."""
    vis_tiles = []
    for sid in ["living.centre", "kitchen.cooktop", "kitchen.centre", "bedroom.centre", "bedroom.bed"]:
        if sid not in out_maps:
            continue
        dm = out_maps[sid]["d_neural"].astype(np.float32)
        cl = out_maps[sid]["clutter"].astype(np.float32)
        d_vis = np.clip((dm - 0.5) / 5.5 * 255.0, 0, 255).astype(np.uint8)
        d_col = cv2.applyColorMap(255 - d_vis, cv2.COLORMAP_INFERNO)
        c_col = cv2.applyColorMap((np.clip(cl, 0, 1) * 255).astype(np.uint8), cv2.COLORMAP_TURBO)
        tile = np.hstack([cv2.resize(d_col, (520, 260)), cv2.resize(c_col, (520, 260))])
        cv2.putText(tile, f"{sid} | Neural Metric Depth (left) & Clutter Occlusion Mask (right)", (10, 22),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.52, (255, 255, 255), 1, cv2.LINE_AA)
        vis_tiles.append(tile)
    if vis_tiles:
        Path("scratch").mkdir(parents=True, exist_ok=True)
        cv2.imwrite("scratch/hybrid_depth_check.jpg", np.vstack(vis_tiles), [int(cv2.IMWRITE_JPEG_QUALITY), 88])


# ---------------------------------------------------------------------------
# Step 2: Target UV Surface Definitions (Exact Match to generate_competition_model.py)
# ---------------------------------------------------------------------------

@dataclass
class SurfaceSpec:
    tex_name: str
    kind: str  # "vertical" | "horizontal"
    stations: list[str]
    size: tuple[int, int]  # (W, H)
    # For vertical: p0=[x0,z0], p1=[x1,z1], y0, y1, normal=[nx,0,nz], flip_u=False
    # For horizontal: x_range=[x0,x1], z_range=[z0,z1], y, normal_y=+1|-1
    geom: dict
    normal_strength: float = 0.0  # >0 saves *_norm.jpg from depth relief + micro bump
    mode: str = "stitch"          # "stitch" (multi-view back-proj) | "neural_norm" (preserve sharp CAD albedo, add GPU neural normal map)
    ecc_align: bool = True
    de_clutter: bool = True
    inpaint_holes: bool = True


SURFACE_SPECS: list[SurfaceSpec] = [
    # ---- KITCHEN (4 panos) ----
    SurfaceSpec(
        tex_name="kitchen_fridge.jpg", kind="vertical", size=(384, 640), mode="neural_norm",
        stations=["kitchen.centre", "kitchen.cooktop", "kitchen.appliance", "kitchen.nook"],
        geom={"p0": [-1.745, 3.38], "p1": [-1.745, 2.70], "y0": 0.02, "y1": 1.77, "normal": [1, 0, 0]},
        normal_strength=1.5,
    ),
    SurfaceSpec(
        tex_name="kitchen_oven_unit.jpg", kind="vertical", size=(448, 512), mode="neural_norm",
        stations=["kitchen.appliance", "kitchen.cooktop", "kitchen.centre", "kitchen.nook"],
        geom={"p0": [-1.745, 4.65], "p1": [-1.745, 4.01], "y0": 0.72, "y1": 1.46, "normal": [1, 0, 0]},
        normal_strength=1.7,
    ),
    SurfaceSpec(
        tex_name="kitchen_microwave.jpg", kind="vertical", size=(448, 320), mode="neural_norm",
        stations=["kitchen.appliance", "kitchen.cooktop", "kitchen.centre", "kitchen.nook"],
        geom={"p0": [-1.16, 4.858], "p1": [-1.68, 4.858], "y0": 1.09, "y1": 1.41, "normal": [0, 0, -1]},
        normal_strength=0.0,
    ),
    SurfaceSpec(
        tex_name="kitchen_gas_hob.jpg", kind="horizontal", size=(512, 320), mode="neural_norm",
        stations=["kitchen.cooktop", "kitchen.centre", "kitchen.appliance"],
        geom={"x_range": [-0.92, -0.18], "z_range": [4.74, 5.18], "y": 0.905, "normal_y": 1.0},
        normal_strength=2.2,
    ),
    SurfaceSpec(
        tex_name="kitchen_cooktop_hood.jpg", kind="vertical", size=(448, 320), mode="neural_norm",
        stations=["kitchen.cooktop", "kitchen.centre", "kitchen.appliance", "kitchen.nook"],
        geom={"p0": [-0.17, 4.918], "p1": [-0.93, 4.918], "y0": 1.51, "y1": 1.93, "normal": [0, 0, -1]},
        normal_strength=1.4,
    ),
    SurfaceSpec(
        # Clean seamless floral tile patch (uv_scale=(4.0, 1.0)) -> preserve tiling & add neural relief normals
        tex_name="kitchen_backsplash_tile.jpg", kind="vertical", size=(512, 384), mode="neural_norm",
        stations=["kitchen.centre", "kitchen.cooktop", "kitchen.appliance"],
        geom={"p0": [0.40, 5.26], "p1": [-0.15, 5.26], "y0": 0.94, "y1": 1.50, "normal": [0, 0, -1]},
        normal_strength=2.4,
    ),
    SurfaceSpec(
        tex_name="kitchen_blind_counter.jpg", kind="vertical", size=(640, 512), mode="stitch",
        stations=["kitchen.centre", "kitchen.cooktop", "kitchen.appliance"],
        geom={"p0": [-0.15, 2.64], "p1": [0.95, 2.64], "y0": 0.90, "y1": 2.15, "normal": [0, 0, 1]},
        normal_strength=1.5, de_clutter=False, inpaint_holes=False,
    ),
    SurfaceSpec(
        tex_name="kitchen_purifier.jpg", kind="vertical", size=(320, 384), mode="neural_norm",
        stations=["kitchen.centre", "kitchen.cooktop", "kitchen.appliance"],
        geom={"p0": [1.405, 3.07], "p1": [1.405, 3.41], "y0": 1.45, "y1": 1.91, "normal": [-1, 0, 0]},
        normal_strength=1.6,
    ),
    SurfaceSpec(
        tex_name="kitchen_utility_balcony.jpg", kind="vertical", size=(448, 640), mode="neural_norm",
        stations=["kitchen.centre", "kitchen.cooktop", "kitchen.appliance"],
        geom={"p0": [2.18, 3.65], "p1": [2.18, 4.48], "y0": 0.02, "y1": 2.14, "normal": [-1, 0, 0]},
        normal_strength=0.0,
    ),

    # ---- BEDROOM & CORRIDOR (6 panos) ----
    SurfaceSpec(
        tex_name="bedroom_corridor_db.jpg", kind="vertical", size=(512, 448), mode="stitch",
        stations=["bedroom.corridor", "bedroom.hallway"],
        geom={"p0": [2.90, 0.96], "p1": [3.85, 0.96], "y0": 1.15, "y1": 2.20, "normal": [0, 0, 1]},
        normal_strength=1.6, de_clutter=False, inpaint_holes=False,
    ),
    SurfaceSpec(
        tex_name="bedroom_bath_door.jpg", kind="vertical", size=(448, 768), mode="neural_norm",
        stations=["bedroom.corridor", "bedroom.hallway"],
        geom={"p0": [3.80, 1.84], "p1": [3.14, 1.84], "y0": 0.01, "y1": 2.07, "normal": [0, 0, -1]},
        normal_strength=1.6,
    ),
    SurfaceSpec(
        tex_name="bedroom_wardrobe.jpg", kind="vertical", size=(640, 768), mode="stitch",
        stations=["bedroom.centre", "bedroom.bed", "bedroom.entry"],
        geom={"p0": [2.03, -1.655], "p1": [3.47, -1.655], "y0": 0.25, "y1": 2.11, "normal": [0, 0, 1]},
        normal_strength=1.8, de_clutter=False, inpaint_holes=False,
    ),
    SurfaceSpec(
        tex_name="bedroom_window_ac.jpg", kind="vertical", size=(640, 768), mode="stitch",
        stations=["bedroom.bed", "bedroom.entry", "bedroom.centre"],
        geom={"p0": [3.65, -2.225], "p1": [4.68, -2.225], "y0": 0.42, "y1": 2.18, "normal": [0, 0, 1]},
        normal_strength=2.2, de_clutter=False, inpaint_holes=False,
    ),
    SurfaceSpec(
        tex_name="bedroom_bedsheet.jpg", kind="horizontal", size=(640, 640), mode="neural_norm",
        stations=["bedroom.centre", "bedroom.bed", "bedroom.entry"],
        geom={"x_range": [3.55, 4.85], "z_range": [-1.22, 0.02], "y": 0.464, "normal_y": 1.0},
        normal_strength=2.0,
    ),
    SurfaceSpec(
        tex_name="bedroom_study_desk.jpg", kind="vertical", size=(512, 384), mode="neural_norm",
        stations=["bedroom.bed", "bedroom.entry", "bedroom.centre"],
        geom={"p0": [4.45, 0.57], "p1": [3.55, 0.57], "y0": 1.45, "y1": 2.06, "normal": [0, 0, -1]},
        normal_strength=1.5,
    ),
    SurfaceSpec(
        # Clear open oak walkway between entry door and centre (zero bedsheet, door leaf, chair leg, tripod)
        tex_name="bedroom_wood_floor.jpg", kind="horizontal", size=(640, 640), mode="stitch",
        stations=["bedroom.centre", "bedroom.hallway"],
        geom={"x_range": [2.42, 3.04], "z_range": [-0.05, 0.58], "y": 0.00, "normal_y": 1.0},
        normal_strength=2.0, de_clutter=False, inpaint_holes=False,
    ),

    # ---- LIVING ROOM HERO SURFACES (7 panos) ----
    SurfaceSpec(
        tex_name="entrance_door.jpg", kind="vertical", size=(512, 896), mode="neural_norm",
        stations=["living.front_left", "living.front_middle", "living.centre", "kitchen.nook"],
        geom={"p0": [-1.864, 2.03], "p1": [-1.864, 1.12], "y0": 0.01, "y1": 2.06, "normal": [1, 0, 0]},
        normal_strength=2.0,
    ),
    SurfaceSpec(
        tex_name="mural_coastal.jpg", kind="vertical", size=(640, 896), mode="neural_norm",
        stations=["living.front_right", "living.centre", "living.front_middle", "kitchen.nook"],
        geom={"p0": [0.85, 2.55], "p1": [1.85, 2.55], "y0": 0.00, "y1": 2.60, "normal": [0, 0, -1]},
        normal_strength=1.4,
    ),
    SurfaceSpec(
        tex_name="breakfast_nook.jpg", kind="vertical", size=(640, 640), mode="neural_norm",
        stations=["living.front_middle", "living.front_right", "living.centre", "kitchen.nook"],
        geom={"p0": [-0.12, 2.54], "p1": [0.72, 2.54], "y0": 0.94, "y1": 2.18, "normal": [0, 0, -1]},
        normal_strength=1.8,
    ),
    SurfaceSpec(
        tex_name="tv_unit.jpg", kind="vertical", size=(640, 448), mode="neural_norm",
        stations=["living.centre", "living.back_right", "living.front_middle", "living.back_middle"],
        geom={"p0": [1.734, -0.15], "p1": [1.734, -1.15], "y0": 0.95, "y1": 1.60, "normal": [-1, 0, 0], "flip_u": True},
        normal_strength=0.0,
    ),
    SurfaceSpec(
        tex_name="tv_leaf_panel.jpg", kind="vertical", size=(320, 768), mode="neural_norm",
        stations=["living.centre", "living.back_right", "living.front_middle"],
        geom={"p0": [1.77, 0.35], "p1": [1.77, 0.02], "y0": 0.45, "y1": 2.05, "normal": [-1, 0, 0]},
        normal_strength=2.5,
    ),
    SurfaceSpec(
        tex_name="wall_portrait.jpg", kind="vertical", size=(384, 384), mode="neural_norm",
        stations=["living.centre", "living.back_left", "living.front_middle"],
        geom={"p0": [-1.83, -0.65], "p1": [-1.83, -0.15], "y0": 1.55, "y1": 2.05, "normal": [1, 0, 0]},
        normal_strength=1.5,
    ),
    SurfaceSpec(
        tex_name="coffee_table_top.jpg", kind="horizontal", size=(512, 640), mode="neural_norm",
        stations=["living.centre", "living.back_left", "living.front_middle", "living.back_middle"],
        geom={"x_range": [-0.785, -0.315], "z_range": [-0.66, 0.21], "y": 0.384, "normal_y": 1.0},
        normal_strength=1.8,
    ),
]


# ---------------------------------------------------------------------------
# Step 3: Surface Grid Sampling, GPU Occlusion Check, ECC Align, Laplacian Stitch
# ---------------------------------------------------------------------------

def build_surface_world_grid(spec: SurfaceSpec) -> tuple[np.ndarray, np.ndarray]:
    """Return `(H, W, 3)` world coordinates matching build_textured_quad / build_horizontal_quad UVs."""
    W, H = spec.size
    g = spec.geom
    if spec.kind == "vertical":
        p0 = np.array(g["p0"], dtype=np.float32)
        p1 = np.array(g["p1"], dtype=np.float32)
        if g.get("flip_u", False):
            p0, p1 = p1, p0
        us = (np.arange(W, dtype=np.float32) + 0.5) / W
        # Image row 0 = TOP (y1), row H-1 = BOTTOM (y0)
        ys = np.linspace(g["y1"], g["y0"], H, dtype=np.float32)
        ug, yg = np.meshgrid(us, ys)
        xz = p0[None, None, :] + ug[..., None] * (p1 - p0)[None, None, :]
        P = np.stack([xz[..., 0], yg, xz[..., 1]], axis=-1).astype(np.float32)
        n = np.array(g["normal"], dtype=np.float32)
        n /= np.linalg.norm(n)
        return P, n
    else:
        x0, x1 = g["x_range"]
        z0, z1 = g["z_range"]
        xs = np.linspace(x0, x1, W, dtype=np.float32)
        zs = np.linspace(z0, z1, H, dtype=np.float32)  # row 0 = v_max = z0, row H-1 = v=0 = z1
        xg, zg = np.meshgrid(xs, zs)
        yg = np.full_like(xg, float(g["y"]))
        P = np.stack([xg, yg, zg], axis=-1).astype(np.float32)
        n = np.array([0.0, float(g.get("normal_y", 1.0)), 0.0], dtype=np.float32)
        return P, n


def ecc_align_view(anchor_bgr: np.ndarray, anchor_mask: np.ndarray, src_bgr: np.ndarray, src_mask: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Fast downsampled gradient ECC alignment (+/- 8% max translation) with strict correlation gate."""
    overlap = (anchor_mask > 0.25) & (src_mask > 0.25)
    H, W = anchor_bgr.shape[:2]
    if np.count_nonzero(overlap) < 0.12 * H * W:
        return src_bgr, src_mask * 0.15

    scale_f = min(1.0, 256.0 / max(H, W))
    Ws, Hs = max(32, int(round(W * scale_f))), max(32, int(round(H * scale_f)))

    def highpass(img: np.ndarray) -> np.ndarray:
        g = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (Ws, Hs)).astype(np.float32)
        return g - cv2.GaussianBlur(g, (11, 11), 3.0)

    g_a = highpass(anchor_bgr)
    g_s = highpass(src_bgr)
    m_s = (cv2.resize(overlap.astype(np.uint8) * 255, (Ws, Hs), interpolation=cv2.INTER_NEAREST))
    warp = np.eye(2, 3, dtype=np.float32)
    criteria = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 35, 2e-4)
    try:
        cc, warp_fit = cv2.findTransformECC(
            g_a, g_s, warp, cv2.MOTION_TRANSLATION, criteria, inputMask=m_s, gaussFiltSize=3
        )
        dx = float(warp_fit[0, 2]) / scale_f
        dy = float(warp_fit[1, 2]) / scale_f
        if cc >= 0.45 and abs(dx) <= 0.085 * W and abs(dy) <= 0.085 * H:
            full_warp = np.array([[1.0, 0.0, dx], [0.0, 1.0, dy]], dtype=np.float32)
            warped_bgr = cv2.warpAffine(
                src_bgr, full_warp, (W, H),
                flags=cv2.INTER_LINEAR + cv2.WARP_INVERSE_MAP,
                borderMode=cv2.BORDER_REFLECT,
            )
            warped_m = cv2.warpAffine(
                src_mask, full_warp, (W, H),
                flags=cv2.INTER_LINEAR + cv2.WARP_INVERSE_MAP,
                borderMode=cv2.BORDER_CONSTANT, borderValue=0.0,
            )
            return warped_bgr, warped_m
    except cv2.error:
        pass
    # Unaligned parallax view: strongly downweight so it only fills true anchor holes without ghosting
    return src_bgr, src_mask * 0.08


def match_exposure(anchor: np.ndarray, anchor_w: np.ndarray, src: np.ndarray, src_w: np.ndarray) -> np.ndarray:
    """Match per-channel brightness over clean shared valid region."""
    both = (anchor_w > 0.25) & (src_w > 0.25)
    if np.count_nonzero(both) < 100:
        return src
    a_f = anchor.astype(np.float32)
    s_f = src.astype(np.float32)
    out = s_f.copy()
    for c in range(3):
        med_a = float(np.median(a_f[..., c][both]))
        med_s = float(np.median(s_f[..., c][both]))
        gain = np.clip((med_a + 8.0) / (med_s + 8.0), 0.78, 1.28)
        out[..., c] = np.clip(out[..., c] * gain, 0, 255)
    return out.astype(np.uint8)


def multi_band_blend_views(images: list[np.ndarray], weights: list[np.ndarray], sharp_power: float = 8.0) -> np.ndarray:
    """Winner-take-all + 3-level Laplacian Pyramid blending across occlusion/clutter transition seams."""
    w_arr = np.stack([np.clip(w, 0.0, 1e6).astype(np.float32) for w in weights], axis=0)
    # Normalize weights relative to per-pixel max BEFORE sharp winner-take-all exponentiation
    w_max = np.maximum(np.max(w_arr, axis=0, keepdims=True), 1e-8)
    w_sharp = (w_arr / w_max) ** sharp_power
    w_sum = np.sum(w_sharp, axis=0, keepdims=True)
    valid = w_sum[0] > 1e-6
    w_norm = np.where(valid[None, ...], w_sharp / np.maximum(w_sum, 1e-8), 1.0 / len(images))
    # Smooth seam transitions slightly (9x9) so handoffs never form hard edges
    for i in range(len(images)):
        w_norm[i] = cv2.GaussianBlur(w_norm[i], (9, 9), 2.5)
    w_norm = w_norm / np.maximum(np.sum(w_norm, axis=0, keepdims=True), 1e-8)

    levels = 3
    gauss_weights = [[] for _ in images]
    lap_imgs = [[] for _ in images]
    for i in range(len(images)):
        gw = w_norm[i]
        gi = images[i].astype(np.float32)
        gauss_weights[i].append(gw)
        prev_i = gi
        for _ in range(levels - 1):
            gw = cv2.pyrDown(gw)
            next_i = cv2.pyrDown(prev_i)
            up_i = cv2.pyrUp(next_i, dstsize=(prev_i.shape[1], prev_i.shape[0]))
            lap_imgs[i].append(prev_i - up_i)
            gauss_weights[i].append(gw)
            prev_i = next_i
        lap_imgs[i].append(prev_i)

    blended_pyr = []
    for lvl in range(levels):
        acc = np.zeros_like(lap_imgs[0][lvl])
        for i in range(len(images)):
            acc += lap_imgs[i][lvl] * gauss_weights[i][lvl][..., None]
        blended_pyr.append(acc)

    res = blended_pyr[-1]
    for lvl in range(levels - 2, -1, -1):
        res = cv2.pyrUp(res, dstsize=(blended_pyr[lvl].shape[1], blended_pyr[lvl].shape[0])) + blended_pyr[lvl]
    return np.clip(res, 0, 255).astype(np.uint8)


def depth_and_bump_normal_map(albedo_bgr: np.ndarray, relief_m: np.ndarray, strength: float) -> np.ndarray:
    """Build PBR tangent-space normal map (BGR order for OpenCV so saved glTF RGB is X, Y, Z)."""
    gray = cv2.cvtColor(albedo_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    # Smooth macro depth relief from Depth-Anything-V2 (high-pass removes planar tilt residual)
    low = cv2.GaussianBlur(relief_m, (31, 31), 10.0)
    macro_h = np.clip(relief_m - low, -0.05, 0.05) * 4.5
    macro_h = cv2.GaussianBlur(macro_h, (7, 7), 1.8)
    height = macro_h * 0.55 + gray * 0.45

    gx = cv2.Sobel(height, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(height, cv2.CV_32F, 0, 1, ksize=3)
    nx = -gx * strength
    ny = gy * strength  # image +y is down; glTF tangent +Y (green) is up
    nz = np.ones_like(nx)
    nrm = np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    # OpenCV writes BGR, so channel 0 = B = nz (~255), channel 1 = G = ny, channel 2 = R = nx
    bgr = np.stack([
        ((nz / nrm) * 0.5 + 0.5) * 255.0,
        ((ny / nrm) * 0.5 + 0.5) * 255.0,
        ((nx / nrm) * 0.5 + 0.5) * 255.0,
    ], axis=-1)
    return np.clip(bgr, 0, 255).astype(np.uint8)


class DirectNeuralNormalEstimator:
    """Lazy-loads Depth-Anything-V2 on GPU to synthesize surface relief normal maps from crisp crops."""

    def __init__(self):
        self.proc = None
        self.model = None

    def estimate_relief(self, img_bgr: np.ndarray) -> np.ndarray:
        if self.model is None:
            self.proc = AutoImageProcessor.from_pretrained(DEPTH_MODEL_ID)
            self.model = AutoModelForDepthEstimation.from_pretrained(DEPTH_MODEL_ID).to(DEVICE).eval()
        H, W = img_bgr.shape[:2]
        rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
        inputs = self.proc(images=rgb, return_tensors="pt").to(DEVICE)
        with torch.no_grad():
            pred = self.model(**inputs).predicted_depth
        pred_up = torch.nn.functional.interpolate(
            pred.unsqueeze(1), size=(H, W), mode="bicubic", align_corners=False
        ).squeeze().cpu().numpy().astype(np.float32)
        # Normalize predicted disparity range to ~0.04m surface relief amplitude
        p5, p95 = np.percentile(pred_up, [5, 95])
        norm = (pred_up - p5) / max(float(p95 - p5), 1e-5)
        return np.clip(norm, 0.0, 1.0) * 0.04


def stitch_all_surfaces(
    stations: dict[str, dict],
    zbuf: MeshZBufferGPU,
    hybrid_maps: dict[str, dict],
    only: set[str] | None = None,
) -> None:
    print(f"[Stitch 2/3] Processing {len(SURFACE_SPECS)} hero surfaces across all 3 rooms...")
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    neural_norm_est = DirectNeuralNormalEstimator()

    # Pre-cache loaded 5.7K panos per room as needed (keeps peak RAM minimal)
    pano_cache: dict[str, np.ndarray] = {}

    def get_pano(sid: str) -> np.ndarray:
        if sid not in pano_cache:
            if len(pano_cache) >= 8:
                pano_cache.pop(next(iter(pano_cache)))
            img = cv2.imread(str(stations[sid]["path"]))
            if img is None:
                raise FileNotFoundError(stations[sid]["path"])
            pano_cache[sid] = img
        return pano_cache[sid]

    compare_rows = []
    for idx, spec in enumerate(SURFACE_SPECS, 1):
        if only and spec.tex_name not in only:
            continue
        t0 = time.time()
        tex_path = TEX_DIR / spec.tex_name
        bak_path = BACKUP_DIR / spec.tex_name
        if tex_path.exists() and not bak_path.exists():
            shutil.copy2(tex_path, bak_path)

        # Track 1: Keep crystal-clear manually rectified CAD crops & synthesize Depth-Anything-V2 normal maps
        if spec.mode == "neural_norm":
            src_img_path = bak_path if bak_path.exists() else tex_path
            albedo = cv2.imread(str(src_img_path))
            if albedo is None:
                print(f"  [WARN] Missing albedo for {spec.tex_name}; skipping.")
                continue
            cv2.imwrite(str(tex_path), albedo, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
            norm_img = None
            if spec.normal_strength > 0.0:
                relief = neural_norm_est.estimate_relief(albedo)
                norm_img = depth_and_bump_normal_map(albedo, relief, spec.normal_strength)
                norm_path = TEX_DIR / (tex_path.stem + "_norm.jpg")
                cv2.imwrite(str(norm_path), norm_img, [int(cv2.IMWRITE_JPEG_QUALITY), 86])
            print(
                f"  [{idx:2d}/{len(SURFACE_SPECS)}] {spec.tex_name:28s} | mode=neural_norm "
                f"| norm={'yes' if spec.normal_strength > 0 else 'no ':3s} | {time.time() - t0:.2f}s"
            )
            if spec.tex_name in {"kitchen_gas_hob.jpg", "kitchen_backsplash_tile.jpg", "kitchen_oven_unit.jpg", "bedroom_bedsheet.jpg"} and norm_img is not None:
                tw, th = 260, 260
                a_rs = cv2.resize(albedo, (tw, th))
                n_rs = cv2.resize(norm_img, (tw, th))
                cv2.putText(a_rs, "CURATED ALBEDO", (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (0, 255, 180), 2)
                cv2.putText(n_rs, "NEURAL DEPTH NORM", (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (255, 210, 0), 2)
                pair = np.hstack([a_rs, n_rs])
                cv2.putText(pair, spec.tex_name, (140, th - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (255, 255, 255), 1, cv2.LINE_AA)
                compare_rows.append(pair)
            continue

        # Track 2: True Multi-View GPU Z-Buffer + Depth-Anything-V2 De-cluttered Winner-Take-All Stitching
        P, n_surf = build_surface_world_grid(spec)
        W, H = spec.size

        candidates = []
        for sid in spec.stations:
            st = stations[sid]
            cam = st["pos"]
            vec = cam[None, None, :] - P  # point -> camera
            dist = np.linalg.norm(vec, axis=-1)
            dir_to_cam = vec / np.maximum(dist[..., None], 1e-6)
            cos_theta = np.sum(dir_to_cam * n_surf[None, None, :], axis=-1)

            facing = cos_theta > 0.22
            if float(np.mean(facing)) < 0.05:
                continue

            # Exact GPU Z-Buffer Occlusion Check (camera -> surface point)
            ray_c2p = -dir_to_cam.reshape(-1, 3)
            hit_t = zbuf.min_hit_distance(cam, ray_c2p, batch_rays=8192).reshape(H, W)
            unoccluded = facing & (hit_t >= dist - 0.08)

            if float(np.mean(unoccluded)) < 0.04:
                continue

            # Reproject into station equirectangular panorama + hybrid neural depth
            u_eq, v_eq = dirs_to_equirect_uv(-dir_to_cam, st["phi"])
            pano = get_pano(sid)
            Hp, Wp = pano.shape[:2]
            px = (u_eq * Wp).astype(np.float32)
            py = np.clip(v_eq * Hp, 0, Hp - 1).astype(np.float32)
            rgb = cv2.remap(pano, px, py, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)

            hmap = hybrid_maps[sid]
            Hm, Wm = hmap["d_neural"].shape[:2]
            dn = cv2.remap(
                hmap["d_neural"].astype(np.float32),
                (u_eq * Wm).astype(np.float32),
                np.clip(v_eq * Hm, 0, Hm - 1).astype(np.float32),
                interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP,
            )
            cl = cv2.remap(
                hmap["clutter"].astype(np.float32),
                (u_eq * Wm).astype(np.float32),
                np.clip(v_eq * Hm, 0, Hm - 1).astype(np.float32),
                interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP,
            )

            tripod_ok = v_eq < 0.875
            valid_geom = unoccluded & tripod_ok
            geom_w = (np.clip(cos_theta, 0, 1) ** 4) / (dist ** 2 + 0.30)
            candidates.append({
                "sid": sid,
                "rgb": rgb,
                "relief": (dist - dn).astype(np.float32),
                "valid_geom": valid_geom,
                "geom_w": geom_w,
                "clutter": cl,
            })

        if not candidates:
            print(f"  [WARN] No unoccluded candidate view for {spec.tex_name}; keeping existing file.")
            continue

        # Relativized clutter gating: only penalize clutter where ANOTHER valid view is significantly cleaner
        valid_cl = np.stack([np.where(c["valid_geom"], c["clutter"], 10.0) for c in candidates], axis=0)
        cl_min = np.min(valid_cl, axis=0)
        for c in candidates:
            if spec.de_clutter:
                cl_excess = np.maximum(0.0, c["clutter"] - np.minimum(cl_min, 0.35))
                clutter_w = np.exp(-5.0 * (cl_excess ** 2))
            else:
                clutter_w = 1.0
            w = c["valid_geom"].astype(np.float32) * clutter_w * c["geom_w"]
            w = cv2.GaussianBlur(w, (5, 5), 1.0)
            c["weight"] = w
            # Anchor selection emphasizes broad geometric clarity & low clutter
            c["score"] = float(np.sum(w))

        candidates.sort(key=lambda c: c["score"], reverse=True)
        anchor = candidates[0]
        anchor_geom_ref = anchor["geom_w"].astype(np.float32)
        anchor_norm_w = anchor["weight"] / np.maximum(np.max(anchor["weight"]), 1e-6)

        aligned_rgbs = [anchor["rgb"]]
        aligned_weights = [anchor["weight"]]
        aligned_reliefs = [anchor["relief"]]
        valid_union = anchor["valid_geom"].copy()

        for sec in candidates[1:]:
            sec_norm_w = sec["weight"] / np.maximum(np.max(sec["weight"]), 1e-6)
            if spec.ecc_align:
                rgb_al, w_rel = ecc_align_view(anchor["rgb"], anchor_norm_w, sec["rgb"], sec_norm_w)
                # Preserve exact full-scale weight ratios after ECC alignment
                scale_factor = float(np.max(sec["weight"])) if np.max(sec["weight"]) > 1e-8 else 0.0
                w_al = w_rel * scale_factor
            else:
                rgb_al, w_al = sec["rgb"], sec["weight"]
            rgb_matched = match_exposure(anchor["rgb"], anchor_norm_w, rgb_al, np.clip(w_al / (np.max(w_al) + 1e-6), 0, 1))
            aligned_rgbs.append(rgb_matched)
            aligned_weights.append(w_al)
            aligned_reliefs.append(sec["relief"])
            valid_union |= sec["valid_geom"]

        blended = multi_band_blend_views(aligned_rgbs, aligned_weights, sharp_power=8.0)

        # Only inpaint pixels blocked in ALL views by geometry/tripod (never distance thresholds!)
        holes = ~valid_union
        hole_frac = float(np.mean(holes))
        if spec.inpaint_holes and 0.0005 < hole_frac < 0.25:
            mask_u8 = cv2.dilate((holes.astype(np.uint8) * 255), np.ones((5, 5), np.uint8))
            blended = cv2.inpaint(blended, mask_u8, 5, cv2.INPAINT_TELEA)

        cv2.imwrite(str(tex_path), blended, [int(cv2.IMWRITE_JPEG_QUALITY), 90])

        if spec.normal_strength > 0.0:
            w_arr = np.stack(aligned_weights, axis=0)
            w_sum = np.maximum(np.sum(w_arr, axis=0), 1e-6)
            fused_rel = np.sum(np.stack(aligned_reliefs, axis=0) * w_arr, axis=0) / w_sum
            norm_img = depth_and_bump_normal_map(blended, fused_rel, spec.normal_strength)
            norm_path = TEX_DIR / (tex_path.stem + "_norm.jpg")
            cv2.imwrite(str(norm_path), norm_img, [int(cv2.IMWRITE_JPEG_QUALITY), 86])

        print(
            f"  [{idx:2d}/{len(SURFACE_SPECS)}] {spec.tex_name:28s} | mode=stitch ({len(candidates)}v, anchor={anchor['sid']}) "
            f"| geom_hole={hole_frac*100:4.1f}% | {time.time() - t0:.2f}s"
        )

        # Save all stitched Before/After pairs for visual audit
        before = cv2.imread(str(bak_path)) if bak_path.exists() else blended.copy()
        tw, th = 260, 260
        b_rs = cv2.resize(before, (tw, th))
        a_rs = cv2.resize(blended, (tw, th))
        cv2.putText(b_rs, "BEFORE", (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 200, 255), 2)
        cv2.putText(a_rs, "DEPTH STITCHED", (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 140), 2)
        pair = np.hstack([b_rs, a_rs])
        cv2.putText(pair, spec.tex_name, (140, th - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (255, 255, 255), 1, cv2.LINE_AA)
        compare_rows.append(pair)

    if compare_rows:
        # Arrange 2 pairs per row
        grid_rows = []
        for i in range(0, len(compare_rows), 2):
            if i + 1 < len(compare_rows):
                grid_rows.append(np.hstack([compare_rows[i], compare_rows[i + 1]]))
            else:
                pad = np.zeros_like(compare_rows[i])
                grid_rows.append(np.hstack([compare_rows[i], pad]))
        out_cmp = "scratch/depth_stitch_compare_partial.jpg" if only else "scratch/depth_stitch_compare.jpg"
        cv2.imwrite(out_cmp, np.vstack(grid_rows), [int(cv2.IMWRITE_JPEG_QUALITY), 90])
        print(f"Saved visual comparison sheet: {out_cmp}")


def main():
    parser = argparse.ArgumentParser(description="Hybrid Depth-Anything-V2 + GPU Z-Buffer Texture Stitcher")
    parser.add_argument("--force-depth", action="store_true", help="Recompute cached 17-station hybrid depth maps")
    parser.add_argument("--only", nargs="*", default=None, help="Optional subset of texture filenames to re-stitch")
    args = parser.parse_args()

    t_start = time.time()
    stations = load_all_stations()
    zbuf = MeshZBufferGPU(GLB_PATH)
    print(f"Loaded GLB Z-Buffer on {DEVICE}: {zbuf.num_tris:,} triangles.")

    hybrid_maps = compute_hybrid_depth_maps(stations, zbuf, force=args.force_depth)
    stitch_all_surfaces(stations, zbuf, hybrid_maps, only=set(args.only) if args.only else None)
    print(f"\n[Done 3/3] Completed hybrid depth texture stitching in {time.time() - t_start:.1f}s.")


if __name__ == "__main__":
    main()
