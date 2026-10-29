# Standard Operating Procedure (SOP): Spatial 3D Data Collection
**Project:** Namma Space Digital Twin Platform  
**Target Environment:** Indoor Residential & Commercial Spaces (e.g., Living Rooms, Galleries, Offices)  
**Revision:** 1.0 (Competition Round 1 Submission)

---

## 1. Objective & Scope

This Standard Operating Procedure (SOP) defines the mandatory protocol for capturing high-fidelity spatial visual data to construct a reliable, metrically accurate 3D digital-twin model. Adherence to this protocol ensures:
- 100% camera registration in Structure-from-Motion (SfM).
- Uniform multi-view angular coverage with zero photogrammetric dead zones.
- Absolute metric scale calibration ($\pm 0.5\%$ error margin).
- Flawless stitching, clean nadir/zenith boundaries, and zero motion blur.

---

## 2. Equipment Specifications & Calibration

### 2.1 Hardware Requirements
| Equipment | Specification | Purpose |
| :--- | :--- | :--- |
| **360° Spherical Camera** | Insta360 X3 / Dual-Fisheye 1/2" Sensor | 5.7K equirectangular image acquisition ($5952 \times 2976$ px per frame). |
| **Survey Tripod** | Rigid Carbon-Fiber / Aluminum (No center column flex) | Eliminates vibrational motion blur and ensures vertical axis stability. |
| **Low-Profile Mount** | Slim 1/4" Arca-Swiss Mount (Max diameter $\le 30\text{ mm}$) | Minimizes tripod nadir obstruction footprint. |
| **Laser Distance Meter** | Class II Laser ($\pm 1.5\text{ mm}$ accuracy) | Captures ground-truth physical scale anchors (e.g., door heights, wall spans). |
| **Smartphone / Tablet** | Wi-Fi / Bluetooth Remote Control App | Allows remote shutter triggering to completely eliminate operator visual occlusion. |

### 2.2 Camera Settings Configuration
- **Resolution:** 5.7K 360 Photo ($5952 \times 2976$ px, 2:1 aspect ratio).
- **Shooting Mode:** Single-shot HDR or PureShot (DNG RAW + JPG).
- **ISO:** Strictly fixed to **ISO 100** (or maximum ISO 200 in low-light) to prevent sensor noise from corrupting feature matching.
- **Shutter Speed:** Auto or Manual, locked identically across all stations in a room.
- **White Balance:** Manual locked to **5000K** (or ambient temperature) to prevent inter-frame color shifting.
- **Color Profile:** Standard / Vivid (consistent across all captures).
- **Gyro Stabilization (FlowState):** Enabled (zenith level tolerance $\le 1.0^\circ$).

---

## 3. Spatial Capture Grid & Station Geometry

```
+--------------------------------------------------------------+
|  [Corner: FL]                  [Center: FM]     [Corner: FR] |
|   (-1.60m, 1.54m)              (-0.13m, 1.53m)  (0.90m, 2.00m)|
|  [Doorway: 2.07m Anchor]                                     |
|   (West Wall Z=1.10..2.05m)                                  |
|                     [Room Center: C]                         |
|                      (0.19m, 0.20m)                          |
|                                                              |
|  [Corner: BL]                  [Center: BM]     [Corner: BR] |
|   (-0.55m, -1.87m)             (-0.13m, -1.94m) (1.31m, -1.47m)
+--------------------------------------------------------------+
```

### 3.1 Tripod Height Calibration
- Set the camera lens optical center to strictly **$1.50\text{ m} \pm 0.05\text{ m}$** ($150\text{ cm}$) above the finished floor level.
- Lock all three tripod legs and verify bubble level before every capture.

### 3.2 Station Grid Spacing & Layout
1. **Perimeter Corner Stations:**
   - Position the tripod $0.8\text{ m}$ to $1.2\text{ m}$ away from each room corner.
   - Captures wall intersections, architectural cornices, and baseboards without clipping.
2. **Central Spatial Stations:**
   - Maintain a station-to-station baseline distance of **$1.5\text{ m}$ to $2.5\text{ m}$**.
   - Ensures $\ge 60\%$ visual overlap between adjacent camera stations.
3. **Thresholds & Architectural Transitions:**
   - Place at least one dedicated station directly in front of door openings and room partitions to bridge adjacent spatial zones.

### 3.3 Camera Heading & Optical Seam Alignment
- Standard dual-lens 360 cameras produce stitching seams at $\pm 90^\circ$ relative to the camera face.
- **Rule:** Orient the primary camera lens ($0^\circ$ yaw) parallel to the longest room axis so that optical seams point toward smooth, flat wall sections rather than complex geometric corners or doorways.

---

## 4. Environmental Preparation & Lighting

1. **Uniform Illumination:**
   - Turn ON all ambient ceiling and architectural lights.
   - Close translucent window blinds if intense direct sunlight creates harsh specular glare or overexposed blown-out windows.
2. **Spatial Staging:**
   - Open all interior passage doors completely ($90^\circ$ or pinned back).
   - Ensure zero dynamic motion: no moving pets, fans, or personnel in the frame.
3. **Operator Concealment:**
   - The operator must either:
     - Stand directly behind an adjacent wall/doorway using smartphone remote triggering, OR
     - Position strictly along the $180^\circ$ camera rear vector at maximum distance for software masking.

---

## 5. Metric Scale Anchoring Protocol

To convert arbitrary photogrammetric reconstruction into an absolute metric model:
1. Identify a rigid, permanent architectural reference feature (e.g., standard interior doorway or built-in fixture).
2. Measure the physical height using the laser distance meter (recorded in millimeters, e.g., $2070\text{ mm} = 2.070\text{ m}$).
3. Document the measurement in `data/raw/<room_name>/scale_refs.yaml`:
   ```yaml
   reference_features:
     - name: main_doorway
       type: door_height
       measured_length_m: 2.070
       uncertainty_m: 0.005
       location: [x_approx, z_approx]
   ```

---

## 6. Pre-Flight & Post-Capture Quality Control (QC) Checklist

Before leaving the survey site, the capture technician must verify:

| Checkpoint | Requirement | Verification Method |
| :--- | :--- | :--- |
| **Sharpness / Focus** | Zero motion blur, crisp edges across all $360^\circ$ | Laplacian variance $> 100$ |
| **Zenith Tilt** | Horizon level within $\le 1.5^\circ$ | FlowState metadata / EXIF gravity vector |
| **Coverage Continuity** | Every room surface visible from $\ge 3$ distinct stations | Visual inspection of preview thumbnails |
| **Dynamic Occlusions** | Operator or moving reflections not visible | Inspection of nadir and mirrors |
| **Exposure Stability** | Consistent illumination across all stations | Histogram uniformity cross-check |
| **Scale Anchor** | Laser measurement recorded with $\pm 5\text{ mm}$ precision | Logged in `scale_refs.yaml` |

---

## 7. Pipeline Ingestion Mapping

Data captured via this SOP directly feeds the automated processing stages:
- **Perspective Cropping:** 18 pinhole crops per station ($1600 \times 1600\text{ px}$, $80^\circ$ FOV).
- **Rig-Aware Masking:** Automatic nadir/tripod masking ($\text{pitch} \le -60^\circ$) and seam margin masks ($\pm 12^\circ$).
- **COLMAP SfM:** Global triangulation and bundle adjustment.
- **Metric Scaling:** Alignment matrix derived from the $2.07\text{ m}$ doorway anchor setting floor $Y = 0.00\text{ m}$.
- **3D Digital Twin Delivery:** Production `.glb` model and first-person WASD walkthrough viewer.
