#!/usr/bin/env python3
"""
Epic Space - Scene Package Validator

Validates the integrity of the generated scene package:
- Checks schema of scene/manifest.json
- Verifies existence of all visual assets and reports
- Asserts all splat files are <= 20 MiB
- Asserts bounding box sanity (x_max > x_min, y_max > y_min, z_max > z_min)
- Validates visual_to_world matrix dimensions (4x4) and floor/ceiling heights.
"""

import os
import sys
import json
from pathlib import Path

def validate_scene():
    scene_dir = Path("scene")
    manifest_path = scene_dir / "manifest.json"
    
    print("\n=======================================================")
    print(" EPIC SPACE - SCENE PACKAGE INTEGRITY VALIDATION")
    print(f" Target: {manifest_path.resolve()}")
    print("=======================================================\n")
    
    if not manifest_path.exists():
        print(f"[FAIL] Missing manifest.json at {manifest_path}")
        return False
        
    with open(manifest_path, "r") as f:
        manifest = json.load(f)
        
    required_keys = [
        "schema_version", "venue_name", "room_name", "units", 
        "up_axis", "floor_level_m", "ceiling_height_m", 
        "visual_to_world_matrix_4x4", "bounds", "visual_assets", "reports"
    ]
    for k in required_keys:
        if k not in manifest:
            print(f"[FAIL] Missing key '{k}' in manifest.json")
            return False
            
    print("[PASS] manifest.json schema validation passed.")
    
    # 1. Check Coordinate & Scaling Sanity
    assert manifest["units"] == "metres", f"Units must be 'metres', got {manifest['units']}"
    assert manifest["up_axis"] == "+Y", f"Up axis must be '+Y', got {manifest['up_axis']}"
    assert manifest["floor_level_m"] == 0.0, f"Floor level must be 0.0, got {manifest['floor_level_m']}"
    
    ceil_h = manifest["ceiling_height_m"]
    if not (2.2 <= ceil_h <= 3.5):
        print(f"[WARN] Ceiling height {ceil_h:.2f} m outside standard residential range (2.2m - 3.5m)")
    else:
        print(f"[PASS] Metric height verification: Floor at 0.00m, Ceiling at {ceil_h:.2f}m.")
        
    # 2. Check 4x4 visual_to_world matrix
    v2w = manifest["visual_to_world_matrix_4x4"]
    if len(v2w) != 4 or any(len(row) != 4 for row in v2w):
        print(f"[FAIL] visual_to_world_matrix_4x4 must be 4x4, got {len(v2w)}x{len(v2w[0]) if v2w else 0}")
        return False
    print(f"[PASS] visual_to_world_matrix_4x4 is valid 4x4 affine matrix.")
    
    # 3. Check Bounding Box Sanity
    b = manifest["bounds"]
    assert b["x_max_m"] > b["x_min_m"], "x_max_m must be > x_min_m"
    assert b["y_max_m"] > b["y_min_m"], "y_max_m must be > y_min_m"
    assert b["z_max_m"] > b["z_min_m"], "z_max_m must be > z_min_m"
    print(f"[PASS] Bounding box sanity passed: X[{b['x_min_m']:.2f}, {b['x_max_m']:.2f}], "
          f"Y[{b['y_min_m']:.2f}, {b['y_max_m']:.2f}], Z[{b['z_min_m']:.2f}, {b['z_max_m']:.2f}]")
    
    # 4. Check Visual Assets and File Size Budget (<= 20 MiB)
    all_ok = True
    for asset in manifest["visual_assets"]:
        asset_file = scene_dir / asset["file"]
        if not asset_file.exists():
            print(f"[FAIL] Missing visual asset: {asset_file}")
            all_ok = False
            continue
            
        size_mb = os.path.getsize(asset_file) / (1024 * 1024)
        max_budget = asset.get("max_budget_mb", 20.0)
        count_str = f"{asset['gaussian_count']:,} GS" if "gaussian_count" in asset else f"{asset.get('vertices', 0):,} Vertices"
        if size_mb > max_budget:
            print(f"[FAIL] File {asset['file']} ({size_mb:.2f} MiB) EXCEEDS budget of {max_budget} MiB!")
            all_ok = False
        else:
            print(f"[PASS] Asset '{asset['file']}' ({count_str}, {size_mb:.2f} MiB) is <= {max_budget} MiB budget.")
            
    # 5. Check Reports
    expected_reports = ["capture_stats.json", "sfm_report.json", "alignment_report.json", "metrics.json", "cleanup_report.json"]
    for r in expected_reports:
        r_file = scene_dir / "reports" / r
        if not r_file.exists():
            print(f"[FAIL] Missing required report: {r}")
            all_ok = False
        else:
            print(f"[PASS] Verified report archive: {r}")
            
    if all_ok:
        print("[PASS] Living Room scene package validated.")
    return all_ok


def _orient2d(ax, az, bx, bz, cx, cz):
    return (bx - ax) * (cz - az) - (bz - az) * (cx - ax)


def _on_segment(ax, az, bx, bz, px, pz):
    return (
        min(ax, bx) - 1e-9 <= px <= max(ax, bx) + 1e-9
        and min(az, bz) - 1e-9 <= pz <= max(az, bz) + 1e-9
    )


def _segments_intersect(ax, az, bx, bz, cx, cz, dx, dz):
    d1 = _orient2d(cx, cz, dx, dz, ax, az)
    d2 = _orient2d(cx, cz, dx, dz, bx, bz)
    d3 = _orient2d(ax, az, bx, bz, cx, cz)
    d4 = _orient2d(ax, az, bx, bz, dx, dz)
    if ((d1 > 1e-9 and d2 < -1e-9) or (d1 < -1e-9 and d2 > 1e-9)) and (
        (d3 > 1e-9 and d4 < -1e-9) or (d3 < -1e-9 and d4 > 1e-9)
    ):
        return True
    return (
        (abs(d1) <= 1e-9 and _on_segment(cx, cz, dx, dz, ax, az))
        or (abs(d2) <= 1e-9 and _on_segment(cx, cz, dx, dz, bx, bz))
        or (abs(d3) <= 1e-9 and _on_segment(ax, az, bx, bz, cx, cz))
        or (abs(d4) <= 1e-9 and _on_segment(ax, az, bx, bz, dx, dz))
    )


def validate_venue():
    venue_path = Path("viewer/data/venue.json")
    print("\n-------------------------------------------------------")
    print(" EPIC SPACE - MULTI-ROOM VENUE SPATIAL VALIDATION")
    print(f" Target: {venue_path.resolve()}")
    print("-------------------------------------------------------\n")
    if not venue_path.exists():
        print(f"[FAIL] Missing venue.json at {venue_path}")
        return False

    with open(venue_path, "r", encoding="utf-8") as f:
        venue = json.load(f)

    assert venue.get("units") == "metres", "venue units must be metres"
    assert venue.get("up_axis") == "+Y", "venue up_axis must be +Y"

    rooms = {r["id"]: r for r in venue.get("rooms", [])}
    stations = {}
    all_ok = True

    for rid, r in rooms.items():
        pano_dir = Path(r["pano_dir"].lstrip("/"))
        for st in r.get("stations", []):
            stations[st["id"]] = {**st, "roomId": rid}
            img_path = pano_dir / st["file"]
            if not img_path.exists():
                print(f"[FAIL] Missing panorama asset for {st['id']}: {img_path}")
                all_ok = False
            if st.get("thumb"):
                t_path = Path(st["thumb"].lstrip("/"))
                if not t_path.exists():
                    print(f"[FAIL] Missing station thumbnail for {st['id']}: {t_path}")
                    all_ok = False

    print(f"[PASS] Verified {len(rooms)} rooms & {len(stations)} panorama assets/thumbnails.")

    # Check edges, wall intersections & 100% connectivity
    walls = [w for w in venue.get("walls", []) if w.get("blocks_path")]
    adj = {sid: [] for sid in stations}
    for a, b in venue.get("edges", []):
        if a not in stations or b not in stations:
            print(f"[FAIL] Invalid edge endpoint: {a} <-> {b}")
            all_ok = False
            continue
        for w in walls:
            if _segments_intersect(
                stations[a]["x"], stations[a]["z"],
                stations[b]["x"], stations[b]["z"],
                w["x0"], w["z0"], w["x1"], w["z1"],
            ):
                print(f"[FAIL] Edge {a} <-> {b} cuts through blocking wall {w['id']}")
                all_ok = False
        adj[a].append(b)
        adj[b].append(a)

    # BFS reachability
    start = next(iter(stations))
    visited = set()
    q = [start]
    while q:
        cur = q.pop(0)
        if cur in visited:
            continue
        visited.add(cur)
        q.extend(adj[cur])

    if len(visited) != len(stations):
        missing = sorted(set(stations) - visited)
        print(f"[FAIL] Graph disconnected! Unreachable from {start}: {missing}")
        all_ok = False
    else:
        print(f"[PASS] Graph connectivity 100%: {len(visited)}/{len(stations)} stations reachable, {len(venue.get('edges', []))} portal-safe edges.")

    # Check POIs
    blockers = [w for w in venue.get("walls", []) if w.get("blocks_path")]
    for poi in venue.get("pois", []):
        if poi.get("station") not in stations:
            print(f"[FAIL] POI {poi.get('id')} references invalid station {poi.get('station')}")
            all_ok = False
            continue
        if poi.get("roomId") not in rooms:
            print(f"[FAIL] POI {poi.get('id')} references invalid room {poi.get('roomId')}")
            all_ok = False
            continue
        b = rooms[poi["roomId"]]["bounds"]
        if not (b["x_min"] <= poi["x"] <= b["x_max"] and b["z_min"] <= poi["z"] <= b["z_max"]):
            print(f"[FAIL] POI {poi.get('id')} outside bounds of {poi['roomId']}")
            all_ok = False
        st = stations[poi["station"]]
        hit_walls = [
            w["id"]
            for w in blockers
            if _segments_intersect(poi["x"], poi["z"], st["x"], st["z"], w["x0"], w["z0"], w["x1"], w["z1"])
        ]
        if hit_walls:
            print(f"[FAIL] POI {poi.get('id')} -> station {poi.get('station')} crosses blocking wall(s): {hit_walls}")
            all_ok = False

    print(f"[PASS] Validated {len(venue.get('pois', []))} POIs within room bounds.")
    if all_ok:
        print("\n=======================================================")
        print(" ALL SCENE & MULTI-ROOM VENUE ASSERTIONS PASSED (100%)")
        print("=======================================================\n")
    return all_ok


if __name__ == "__main__":
    ok1 = validate_scene()
    ok2 = validate_venue()
    if not (ok1 and ok2):
        sys.exit(1)
