# Epic Space: Updated Code Repository & Live Web App Links

**Project:** Epic Space — Multi-Room 360° Spatial Digital Twin, POI Tagging, Search & Walkable Navigation  
**Active Branch (`main`):** [`https://github.com/epicdigital2024-crypto/namma-space/tree/main`](https://github.com/epicdigital2024-crypto/namma-space/tree/main)  
**Live Web App (3D + Floor Paths):** [`https://epic-space.vercel.app`](https://epic-space.vercel.app)  
**Live Interactive POI / Search / A\* Tour:** [`https://epic-space.vercel.app/pano`](https://epic-space.vercel.app/pano)  
**Date:** November 30, 2026

---

## 1. Updated Code Repository Link (`main` Branch)

All Round 2 multi-room POI tagging, spatial indexing, fuzzy search command UI, portal-constrained A\* pathfinding, AR navigation fallbacks, and automated verification suites live on the `main` branch:

- **Repository Branch URL:** [`https://github.com/epicdigital2024-crypto/namma-space/tree/main`](https://github.com/epicdigital2024-crypto/namma-space/tree/main)

### Key Implementation Files on `main`

| Capability | File on `main` | Description |
| :--- | :--- | :--- |
| **Spatial Index & A\* Pathfinding** | [`viewer/js/namma-nav.js`](https://github.com/epicdigital2024-crypto/namma-space/blob/main/viewer/js/namma-nav.js) | Builds room/station/POI index, wall-clear station assignment (`segmentsIntersect`), priority-updated A\* routing, turn-by-turn floor instructions, minimap projection, `localStorage` persistence & JSON export/import. |
| **Command Search UI (`Ctrl+K` / `/`)** | [`viewer/js/search-ui.js`](https://github.com/epicdigital2024-crypto/namma-space/blob/main/viewer/js/search-ui.js) | Keyboard-navigable (`↑`/`↓`/`Enter`/`Esc`) fuzzy search across rooms, stations, POI titles, categories, and tags with **Go Here (Route)** & **Jump Directly** actions. |
| **Multi-Room Venue Dataset** | [`viewer/data/venue.json`](https://github.com/epicdigital2024-crypto/namma-space/blob/main/viewer/data/venue.json) | Unified metric dataset (`+Y` up, floor `Y = 0.00 m`, eye height `1.50 m`) across 3 connected rooms (`Living Room`, `Kitchen`, `Bedroom Suite`), `17` stations, `27` portal-safe edges, `8` wall barriers, and `32` POIs. |
| **Multi-Room 360° Tour & POI Editor** | [`viewer/pano.html`](https://github.com/epicdigital2024-crypto/namma-space/blob/main/viewer/pano.html) | Interactive equirectangular viewer with clickable `.poi-pin` labels, click-to-place (`L`) & edit/re-aim/delete modal, smooth dolly+crossfade transitions, 2D floorplan radar + path polyline, and `ar-nav.js`. |
| **3-Room 3D Living Twin Walkthrough** | [`viewer/model.html`](https://github.com/epicdigital2024-crypto/namma-space/blob/main/viewer/model.html) | WebGL walkable 3D mesh across all 3 rooms with AABB sliding collision, projected clickable 3D POI & portal pins, search integration, and deep-linked handoff into `/viewer/pano.html`. |
| **AR Navigation Controller** | [`viewer/js/ar-nav.js`](https://github.com/epicdigital2024-crypto/namma-space/blob/main/viewer/js/ar-nav.js) | 3-tier AR navigator (Tier 1 WebXR `immersive-ar`, Tier 2 camera + gyro pass-through, Tier 3 desktop AR Waypoint Preview with compass alignment). |
| **Automated Validation & Graph Tests** | [`scripts/test_venue_nav.mjs`](https://github.com/epicdigital2024-crypto/namma-space/blob/main/scripts/test_venue_nav.mjs) & [`scripts/validate_scene.py`](https://github.com/epicdigital2024-crypto/namma-space/blob/main/scripts/validate_scene.py) | Verifies `17/17` station reachability (`289/289` A\* pairs), portal-safe edge/POI wall clearance, search ranking, and scene package integrity. |

---

## 2. Live Web App Links (Production Deployment)

Deployed live on Vercel Edge (`https://epic-space.vercel.app`) with zero installation required across desktop and mobile browsers:

| Experience | Direct Working URL | Verified Interactive Capabilities |
| :--- | :--- | :--- |
| **Interactive Multi-Room 360° Tour, POIs, Search & A\* Floor Paths (Recommended)** | [**https://epic-space.vercel.app/pano**](https://epic-space.vercel.app/pano) | **Click POIs** on-screen (or sidebar chips) to inspect/edit/focus; press `Ctrl+K` or `/` for **spatial search**; generate and follow **walkable A\* floor paths** with 2D minimap polyline, turn-by-turn floor steps, animated hop transitions, and AR waypoint preview. |
| **3-Room Walkable 3D Digital Twin** | [**https://epic-space.vercel.app**](https://epic-space.vercel.app) | **First-person WASD walkable floor paths** across Living Room, Kitchen & Bedroom (`1.50 m` eye height), clickable 3D POI & portal pins (`.m-poi-pin`), `Ctrl+K` search (`Walk / Focus 3D` or `Open 360° Tour`), Orbit Mode, Floorplan, and 360° Pano mode. |
| **Direct Kitchen Station Deep Link** | [**https://epic-space.vercel.app/viewer/pano.html?room=kitchen&station=kitchen.cooktop**](https://epic-space.vercel.app/viewer/pano.html?room=kitchen&station=kitchen.cooktop) | Launches directly at `Cooktop & Island` in the Kitchen with nearby appliance POIs and instant routing back to Living Room or Bedroom Suite. |
| **Direct Bedroom & Queen Bed POI Link** | [**https://epic-space.vercel.app/viewer/pano.html?room=bedroom&station=bedroom.bed&poi=poi-queen-bed**](https://epic-space.vercel.app/viewer/pano.html?room=bedroom&station=bedroom.bed&poi=poi-queen-bed) | Launches at `Beside Queen Bed` automatically oriented onto the Queen Platform Bed POI. |
| **Local Development Server** | `python scripts/stage8_check.py` ([`http://127.0.0.1:8080/viewer/model.html`](http://127.0.0.1:8080/viewer/model.html)) | Local static server bound to `127.0.0.1:8080` serving both `model.html` and `pano.html`. |

---

## 3. Quick Interactive Walkthrough (Evaluating POIs, Search & Floor Paths)

1. **Click on POIs:**
   - Open [`https://epic-space.vercel.app/pano`](https://epic-space.vercel.app/pano) -> click **Enter 360° Tour**.
   - Click any projected gold/blue `.poi-pin` floating badge (such as *Main Entrance Door*, *Kitchen Archway Portal*, or *Geometric Fretwork Screen*) to open the POI Inspector / Editor modal, or toggle **Label (`L`)** to click-place a new custom POI, save to `localStorage`, and export `venue.json`.
   - On [`https://epic-space.vercel.app`](https://epic-space.vercel.app), click any projected `.m-poi-pin` portal or POI pin in Walk, Orbit, or Floorplan mode to cross rooms or focus the 3D camera onto the object.
2. **Execute Spatial Searches (`Ctrl+K` or `/`):**
   - Press `Ctrl+K` (or `/`, or click **Search**) in either [`/pano`](https://epic-space.vercel.app/pano) or [`/`](https://epic-space.vercel.app).
   - Type `queen bed`, `gas cooktop`, or filter by category chips (`Appliances`, `Furniture`, `Portals`, `Rooms`), navigate with `↑`/`↓`, and choose **Go Here (Route)** (`Enter`) or **Jump Directly**.
3. **Follow Generated Walkable Floor Paths:**
   - Selecting **Go Here (Route)** computes the shortest portal-constrained A\* path (for example, `Living -> Bedroom` across Hallway Curtain -> Service Corridor -> Bedroom Entry -> Beside Queen Bed) avoiding solid walls and dividers.
   - Follow the highlighted golden polyline and station markers on the scaled **2D floorplan radar**, read turn-by-turn floor bearings (`Turn left/right X° ...`), and click **Next Hop →** (or the projected `→ Next` floor hotspot ring) or **Start AR** to step smoothly between rooms.
   - Switch into [`https://epic-space.vercel.app`](https://epic-space.vercel.app) **Walk (WASD)** mode via **↗ 3D Twin** to walk the connected floorplan continuously (`WASD` + `Shift` sprint + AABB obstacle sliding collision).

---

## 4. Verification Summary

- `python scripts/validate_scene.py` — Validated 3 rooms, 17 panorama assets & thumbnails, `17/17` connected graph stations, `27` portal-safe edges, and `32` wall-clear POIs within bounds.
- `node scripts/test_venue_nav.mjs` — Verified `289/289` pairwise A\* paths, barrier wall clearance across all 32 POIs, queued priority updates, AR heading calibration, and search ranking.
- Headless Chromium end-to-end verification against live `https://epic-space.vercel.app` (`/` + `/pano` + `/viewer/model.html` + `/viewer/pano.html`) verified live POI clicking, `Ctrl+K` spatial search, multi-room A\* floor navigation, Kitchen/Bedroom deep links, and zero console `SEVERE` errors.

---

## Accompanying Repository Documents

- **Technical Abstract (5 Pages):** [`Technical_Abstract_Epic_Space.pdf`](file:///c:/Namma%20Space/Technical_Abstract_Epic_Space.pdf)
- **Updated Links PDF:** [`Proof_of_Concept_and_Web_Viewer_Link.pdf`](file:///c:/Namma%20Space/Proof_of_Concept_and_Web_Viewer_Link.pdf)
- **Capture SOP Documentation:** [`SOP_DATA_COLLECTION.md`](file:///c:/Namma%20Space/SOP_DATA_COLLECTION.md)
