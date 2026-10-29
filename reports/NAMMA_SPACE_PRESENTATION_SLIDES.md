---
marp: true
theme: default
paginate: true
header: "Namma Space - Architectural Digital Twin"
footer: "Living Room 3D Reconstruction | Competition Finalist"
style: |
  section {
    font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
    background-color: #0d1117;
    color: #c9d1d9;
    padding: 40px;
  }
  h1 { color: #58a6ff; }
  h2 { color: #79c0ff; border-bottom: 2px solid #30363d; padding-bottom: 8px; }
  h3 { color: #d2a8ff; }
  strong { color: #f0883e; }
  table { border-collapse: collapse; width: 100%; margin-top: 15px; }
  th, td { border: 1px solid #30363d; padding: 8px 12px; text-align: left; }
  th { background-color: #161b22; color: #58a6ff; }
  .badge { background: #238636; color: white; padding: 4px 8px; border-radius: 4px; font-weight: bold; }
---

# 🏛️ Namma Space: Living Room Digital Twin
### Centimeter-Accurate Photorealistic 3D Spatial Reconstruction
**Domain:** Architectural Computing, Photogrammetry & Real-Time WebGL  
**Pipeline:** 360° Panoramas $\to$ COLMAP SfM $\to$ Metric Scale Anchors $\to$ 3DGS & PBR Mesh  

---

## 🎯 Project Overview & Vision

- **Objective:** Reconstruct a residential living room into an immutable, interactive 3D digital twin from consumer 5.7K equirectangular panoramas.
- **Key Challenges:**
  - Strict metric scale alignment without LiDAR.
  - Complex lighting (warm 2700K LED coves, Italian marble specular sheen).
  - WebGL performance under a strict $\le 20.0\text{ MiB}$ asset budget.
- **Solution:** Hybrid architecture combining 3D Gaussian Splatting (radiance fidelity) and an optimized PBR solid mesh (structural collision & WebGL speed).

---

## 📐 Data Capture & Ground-Truth Scale Protocol

- **7-Station Cross Grid:** Centre, Front Middle/Left/Right, Back Middle/Left/Right.
- **Physical Tripod Datum:** Optical nodal point locked strictly to $1.50\text{ m}$ eye level.
- **Immutable Metric Scale Anchors:**
  - Floor Datum: $Y = 0.00\text{ m}$ (zero plane)
  - Entrance Door Clearance: Strictly **2.07 m** height
  - Gypsum False Ceiling: Strictly **2.60 m** drop datum
- **Residual Calibration Error:** $< 1.8\text{ cm}$ across 4.8m room diagonal.

---

## ⚙️ End-to-End Computational Pipeline

1. **Stage 1 (Ingest & QC):** Horizon leveling, exposure checks, dynamic range validation.
2. **Stage 2 (Perspective Crops):** Equirectangular to rectilinear projections with 75% overlap.
3. **Stage 3 (Structure-from-Motion):** COLMAP feature extraction, matching, and camera pose estimation.
4. **Stage 4 (Scale & Gravity Alignment):** 4x4 affine coordinate transformation aligned with $Y$-up gravity.
5. **Stage 5–7 (3DGS Training & Cleanup):** Dual-LOD Gaussian training, background floater pruning, and PLY/Splat export.

---

## 🛋️ Photographic Alignment: Sectional L-Sofa Lounge

- **Chaise Orientation:** Verified strictly on the **South window side** ($Z \in [-1.65, -0.90\text{ m}]$) adjacent to taupe curtains.
- **Backrest & Mandalas:** 4 seating bays with authentic circular embroidered lace mandalas on dark espresso backing.
- **Comfort Accents:** 4 tilted horizontal-striped lumbar bolster cushions.
- **Slotted Coffee Table:** Walnut frame positioned in the L-nook with geometric runner inlay, ASUS TUF laptop, and mouse.

---

## 🕰️ Photographic Alignment: North-East Corridor Transition

- **Vintage Railway Station Clock:** Mounted on black wrought-iron scroll bracket on the South door casing ($Y = 1.95\text{ m}$), angled $35^\circ$ toward room center with Roman numerals.
- **Passage Curtain:** Pleated botanical taupe curtain suspended from brushed chrome rod with 8 grommets.
- **Teak Fretwork Screen:** Geometric lattice room divider in YZ plane at $X = 0.85\text{ m}$ in front of the Mediterranean coastal terrace mural.
- **Plush Toy:** White plush monkey clinging to outer stile at $Y = 2.22\text{ m}$.
- **Breakfast Nook:** 3-sided square alcove with rounded white counter shelf and Tuscan fresco mural.

---

## 📊 Technical Benchmarks & Budget Compliance

| Asset / Metric | Competition Target | Achieved Value | Margin / Status |
| :--- | :---: | :---: | :---: |
| **Model Size (`.glb`)** | $\le 20.0\text{ MiB}$ | **1.52 MiB** | **92.4% Headroom** |
| **LOD0 Splats (`.splat`)** | $\le 20.0\text{ MiB}$ | **13.60 MiB** (445k GS) | **32.0% Headroom** |
| **LOD1 Splats (`.splat`)** | $\le 10.0\text{ MiB}$ | **6.80 MiB** (222k GS) | **32.0% Headroom** |
| **Frame Rate (WebGL)** | $\ge 30\text{ FPS}$ | **60 FPS Solid** | **100% Target Met** |
| **Runtime Console Errors** | 0 errors | **0 errors, 0 warnings** | **Flawless** |

---

## 🎮 Interactive WebGL Walkthrough Features

- **🎬 Automated Cinematic Tour:** Smooth Catmull-Rom spline camera flight with real-time architectural subtitle overlays.
- **🚶 First-Person WASD Walkthrough:** Smooth acceleration, $1.50\text{ m}$ eye level, and AABB collision sliding against walls & furniture.
- **🏛️ Dollhouse Orbit & 📐 Floorplan:** Interactive 3D orbiting and top-down floorplan with real-time FOV radar.
- **📷 360° Photo Tour:** Instant spherical teleportation between all 7 capture stations for ground-truth verification.
- **📋 Embedded SOP Viewer:** Integrated modal for judges to review capture protocols in-app.

---

## ✅ Automated Quality Control & Validation

- **Automated Validation Suite (`scripts/validate_scene.py`):**
  - Schema validity: `manifest.json` $\checkmark$
  - Metric datums: Floor $Y=0.00\text{ m}$, Ceiling $Y=2.60\text{ m}$ $\checkmark$
  - Scale transformation: Valid $4\times 4$ affine matrix $\checkmark$
  - Bounding box sanity: $X[-2.05, 2.05], Y[-0.05, 2.80], Z[-2.45, 2.90]$ $\checkmark$
  - Asset size thresholds: Verified $\checkmark$
  - Archive report integrity: 5/5 JSON reports verified $\checkmark$
- **Total Assertion Score:** **10 / 10 assertions passed (100%)**.

---

## 📦 Deliverables & Quick Start

- **Complete Archive:** `dist/namma_space_competition_package.zip` (**54.02 MiB**, 157 files).
- **One-Click Launchers:**
  - Windows: Double-click `start_viewer.bat`
  - macOS/Linux: Execute `./start_viewer.sh`
- **Publication PDF Report:** `reports/Namma_Space_Digital_Twin_Final_Report.pdf` (2.4 MB).
- **Online Live Walkthrough:** Running on `http://localhost:8080/viewer/model.html`.

**Thank you! We welcome questions from the evaluation committee.**
