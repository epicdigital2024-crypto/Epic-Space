#!/usr/bin/env python3
"""
Updates viewer/model.html and viewer/index.html to reflect the square breakfast nook
and North hallway corridor layout in collision obstacles and minimap.
"""

from pathlib import Path

def update_html(path: Path):
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    # 1. Update OBSTACLES
    old_obs = """    const OBSTACLES = [
      // Sectional Sofa Chaise return (South side near window)
      { xMin: -1.82, xMax: -0.28, zMin: -1.68, zMax: -0.88 },
      // Sectional Sofa Main 3-seater section & North Armrest (Middle & North)
      { xMin: -1.82, xMax: -0.85, zMin: -0.92, zMax: 0.60 },
      // Foyer Partition Screen & Shoe Bench
      { xMin: -1.85, xMax: -0.98, zMin: 0.55, zMax: 0.85 },
      // Coffee Table (in L-nook in front of main seating)
      { xMin: -0.85, xMax: -0.25, zMin: -0.72, zMax: 0.28 },
      // Media Console
      { xMin:  1.45, xMax:  1.85, zMin: -1.50, zMax: 0.50 },
      // Sideways Room Divider Screen (in front of coastal mural)
      { xMin:  0.88, xMax:  1.85, zMin: 1.78, zMax: 1.92 },
      // Breakfast Nook (North wall)
      { xMin: -0.20, xMax:  0.82, zMin:  2.10, zMax: 2.55 }
    ];"""

    new_obs = """    const OBSTACLES = [
      // Sectional Sofa Chaise return (South side near window)
      { xMin: -1.82, xMax: -0.28, zMin: -1.68, zMax: -0.88 },
      // Sectional Sofa Main 3-seater section & North Armrest (Middle & North)
      { xMin: -1.82, xMax: -0.85, zMin: -0.92, zMax: 0.60 },
      // Foyer Partition Screen & Shoe Bench
      { xMin: -1.85, xMax: -0.98, zMin: 0.55, zMax: 0.85 },
      // Coffee Table (in L-nook in front of main seating)
      { xMin: -0.85, xMax: -0.25, zMin: -0.72, zMax: 0.28 },
      // Media Console (East wall)
      { xMin:  1.45, xMax:  1.85, zMin: -1.50, zMax: 0.50 },
      // Room Divider Screen (in YZ plane at X = 0.85m, Z: 1.50 to 2.55)
      { xMin:  0.80, xMax:  0.90, zMin: 1.50, zMax: 2.55 },
      // Breakfast Nook Table Shelf (East wall, Z: 1.55 to 2.55, X: 1.35 to 1.85)
      { xMin:  1.35, xMax:  1.85, zMin: 1.55, zMax: 2.55 }
    ];"""

    assert old_obs in content, f"Could not find old_obs in {path}"
    content = content.replace(old_obs, new_obs)

    # 2. Update applyAABBCollision
    old_coll = """      // Check if navigating into East hallway corridor (X in [1.60, 2.90m], Z in [1.05, 1.75m])
      const inHallway = (nextX > 1.60 && nextX <= 2.90 && nextZ >= 1.05 && nextZ <= 1.75);
      // Check if navigating into Kitchen walkthrough corridor (X in [-1.35, -0.55m], Z in [2.30, 3.65m])
      const inKitchen = (nextX >= -1.35 && nextX <= -0.55 && nextZ > 2.30 && nextZ <= 3.65);
      let clampedX, clampedZ;
      if (inHallway) {
        clampedX = Math.max(1.60, Math.min(2.85, nextX));
        clampedZ = Math.max(1.08, Math.min(1.72, nextZ));
        return { x: clampedX, z: clampedZ };
      }"""

    new_coll = """      // Check if navigating into North hallway corridor (X in [0.05, 0.80m], Z in [2.30, 3.65m])
      const inHallway = (nextX >= 0.05 && nextX <= 0.80 && nextZ > 2.30 && nextZ <= 3.65);
      // Check if navigating into Kitchen walkthrough corridor (X in [-1.35, -0.55m], Z in [2.30, 3.65m])
      const inKitchen = (nextX >= -1.35 && nextX <= -0.55 && nextZ > 2.30 && nextZ <= 3.65);
      let clampedX, clampedZ;
      if (inHallway) {
        clampedX = Math.max(0.08, Math.min(0.77, nextX));
        clampedZ = Math.max(2.30, Math.min(3.60, nextZ));
        return { x: clampedX, z: clampedZ };
      }"""

    assert old_coll in content, f"Could not find old_coll in {path}"
    content = content.replace(old_coll, new_coll)

    # 3. Update Minimap Wall & Corridor section
    # Find start of hallway corridor in minimap
    start_str = "      // Hallway Corridor Floor & Perimeter (East wall opening, Z: 0.95 to 1.85, X: 1.85 to 3.20m)"
    end_str = "      // Passage Taupe Curtain (East wall corridor X: 1.825, Z: 0.95 to 1.85)\n      const pc1 = toCanvas(1.825, 0.95);\n      const pc2 = toCanvas(1.825, 1.85);\n      minimapCtx.strokeStyle = '#c2a688';\n      minimapCtx.lineWidth = 2.0;\n      minimapCtx.beginPath();\n      minimapCtx.moveTo(pc1.cx, pc1.cz);\n      minimapCtx.lineTo(pc2.cx, pc2.cz);\n      minimapCtx.stroke();"

    idx_start = content.find(start_str)
    assert idx_start != -1, f"Could not find start_str in {path}"
    idx_end = content.find(end_str)
    assert idx_end != -1, f"Could not find end_str in {path}"
    idx_end += len(end_str)

    new_minimap_section = """      // Hallway Corridor Floor & Perimeter (North wall opening, X: 0.00 to 0.85, Z: 2.55 to 3.80m)
      const cor1 = toCanvas(0.00, 2.55);
      const cor2 = toCanvas(0.85, 3.80);
      minimapCtx.fillStyle = 'rgba(88, 166, 255, 0.12)';
      minimapCtx.fillRect(cor1.cx, cor1.cz, cor2.cx - cor1.cx, cor2.cz - cor1.cz);
      minimapCtx.strokeStyle = '#58a6ff';
      minimapCtx.lineWidth = 2.0;
      minimapCtx.beginPath();
      const corW1 = toCanvas(0.00, 2.55);
      const corW2 = toCanvas(0.00, 3.80);
      const corE1 = toCanvas(0.85, 3.80);
      const corE2 = toCanvas(0.85, 2.55);
      minimapCtx.moveTo(corW1.cx, corW1.cz);
      minimapCtx.lineTo(corW2.cx, corW2.cz);
      minimapCtx.lineTo(corE1.cx, corE1.cz);
      minimapCtx.lineTo(corE2.cx, corE2.cz);
      minimapCtx.stroke();

      // Hallway Passage Opening line in emerald green (X: 0.00 to 0.85, Z: 2.55)
      minimapCtx.strokeStyle = '#2ea043';
      minimapCtx.lineWidth = 3.5;
      minimapCtx.beginPath();
      minimapCtx.moveTo(corW1.cx, corW1.cz);
      minimapCtx.lineTo(corE2.cx, corE2.cz);
      minimapCtx.stroke();

      // Pleated Taupe Curtain across hallway passage (Z = 2.50)
      const pc1 = toCanvas(0.00, 2.50);
      const pc2 = toCanvas(0.85, 2.50);
      minimapCtx.strokeStyle = '#c2a688';
      minimapCtx.lineWidth = 2.5;
      minimapCtx.beginPath();
      minimapCtx.moveTo(pc1.cx, pc1.cz);
      minimapCtx.lineTo(pc2.cx, pc2.cz);
      minimapCtx.stroke();

      // Room Perimeter Walls
      minimapCtx.strokeStyle = '#58a6ff';
      minimapCtx.lineWidth = 2.5;
      // South wall: from -1.85 to 1.85
      const sw1 = toCanvas(-1.85, -2.25);
      const sw2 = toCanvas( 1.85, -2.25);
      minimapCtx.beginPath();
      minimapCtx.moveTo(sw1.cx, sw1.cz);
      minimapCtx.lineTo(sw2.cx, sw2.cz);
      // East wall: continuous unbroken wall from -2.25 to 2.55
      const ew_top = toCanvas(1.85, 2.55);
      minimapCtx.lineTo(ew_top.cx, ew_top.cz);
      // North wall: from East wall (1.85) to hallway opening (0.85) (Square Alcove Back Wall)
      const nw_alcove = toCanvas(0.85, 2.55);
      minimapCtx.lineTo(nw_alcove.cx, nw_alcove.cz);
      minimapCtx.stroke();

      // Coastal Mural on Square Alcove Back Wall (highlight in sky blue)
      minimapCtx.strokeStyle = '#388bfd';
      minimapCtx.lineWidth = 3.5;
      minimapCtx.beginPath();
      minimapCtx.moveTo(nw_alcove.cx, nw_alcove.cz);
      minimapCtx.lineTo(ew_top.cx, ew_top.cz);
      minimapCtx.stroke();

      // North wall segment between hallway corridor and kitchen opening: from 0.00 to -0.45
      minimapCtx.strokeStyle = '#58a6ff';
      minimapCtx.lineWidth = 2.5;
      minimapCtx.beginPath();
      const nw_mid1 = toCanvas(0.00, 2.55);
      const nw_mid2 = toCanvas(-0.45, 2.55);
      minimapCtx.moveTo(nw_mid1.cx, nw_mid1.cz);
      minimapCtx.lineTo(nw_mid2.cx, nw_mid2.cz);
      minimapCtx.stroke();

      // Kitchen Opening (North wall, X: -1.45 to -0.45) in emerald green
      const k1 = toCanvas(-1.45, 2.55);
      const k2 = toCanvas(-0.45, 2.55);
      minimapCtx.strokeStyle = '#2ea043';
      minimapCtx.lineWidth = 3.5;
      minimapCtx.beginPath();
      minimapCtx.moveTo(k1.cx, k1.cz);
      minimapCtx.lineTo(k2.cx, k2.cz);
      minimapCtx.stroke();

      // Kitchen Corridor Walls (extending from 2.55 to 3.80m)
      minimapCtx.strokeStyle = '#58a6ff';
      minimapCtx.lineWidth = 2.0;
      const kw1 = toCanvas(-1.45, 2.55);
      const kw2 = toCanvas(-1.45, 3.80);
      const ke1 = toCanvas(-0.45, 3.80);
      const ke2 = toCanvas(-0.45, 2.55);
      minimapCtx.beginPath();
      minimapCtx.moveTo(kw1.cx, kw1.cz);
      minimapCtx.lineTo(kw2.cx, kw2.cz);
      minimapCtx.lineTo(ke1.cx, ke1.cz);
      minimapCtx.lineTo(ke2.cx, ke2.cz);
      minimapCtx.stroke();

      // Kitchen Countertop along East side of corridor
      const kc1 = toCanvas(-0.80, 2.65);
      const kc2 = toCanvas(-0.45, 3.80);
      minimapCtx.fillStyle = '#30363d';
      minimapCtx.fillRect(kc1.cx, kc1.cz, kc2.cx - kc1.cx, kc2.cz - kc1.cz);

      // North wall west of kitchen: from -1.45 to -1.85
      minimapCtx.strokeStyle = '#58a6ff';
      minimapCtx.lineWidth = 2.5;
      minimapCtx.beginPath();
      const nw3 = toCanvas(-1.45, 2.55);
      const nw4 = toCanvas(-1.85, 2.55);
      const ww1 = toCanvas(-1.85, 2.05);
      minimapCtx.moveTo(nw3.cx, nw3.cz);
      minimapCtx.lineTo(nw4.cx, nw4.cz);
      minimapCtx.lineTo(ww1.cx, ww1.cz);
      minimapCtx.stroke();

      // Entrance Doorway (West wall, Z: 1.10 to 2.05) in orange
      const d1 = toCanvas(-1.85, 1.10);
      const d2 = toCanvas(-1.85, 2.05);
      minimapCtx.strokeStyle = '#f0883e';
      minimapCtx.lineWidth = 3.5;
      minimapCtx.beginPath();
      minimapCtx.moveTo(d1.cx, d1.cz);
      minimapCtx.lineTo(d2.cx, d2.cz);
      minimapCtx.stroke();

      // West wall south of door: from 1.10 to -2.25
      minimapCtx.strokeStyle = '#58a6ff';
      minimapCtx.lineWidth = 2.5;
      minimapCtx.beginPath();
      minimapCtx.moveTo(d1.cx, d1.cz);
      minimapCtx.lineTo(sw1.cx, sw1.cz);
      minimapCtx.stroke();

      // Entrance Doormat (Welcome mat)
      const dm1 = toCanvas(-1.80, 1.25);
      const dm2 = toCanvas(-1.35, 1.90);
      minimapCtx.fillStyle = '#3a2a1a';
      minimapCtx.fillRect(dm1.cx, dm1.cz, dm2.cx - dm1.cx, dm2.cz - dm1.cz);

      // Foyer Partition Screen (West wall to X: -1.05, Z: 0.70)
      const fp1 = toCanvas(-1.85, 0.70);
      const fp2 = toCanvas(-1.05, 0.70);
      minimapCtx.strokeStyle = '#d29922';
      minimapCtx.lineWidth = 2.5;
      minimapCtx.beginPath();
      minimapCtx.moveTo(fp1.cx, fp1.cz);
      minimapCtx.lineTo(fp2.cx, fp2.cz);
      minimapCtx.stroke();

      // Furniture Footprints
      // Sectional Sofa Chaise return (South side near window)
      const ch1 = toCanvas(-1.82, -1.65);
      const ch2 = toCanvas(-0.30, -0.90);
      minimapCtx.fillStyle = '#21262d';
      minimapCtx.fillRect(ch1.cx, ch1.cz, ch2.cx - ch1.cx, ch2.cz - ch1.cz);
      // Sectional Sofa Main 3-Seater Section & Armrest (Middle & North)
      const s1 = toCanvas(-1.82, -0.90);
      const s2 = toCanvas(-0.92,  0.58);
      minimapCtx.fillRect(s1.cx, s1.cz, s2.cx - s1.cx, s2.cz - s1.cz);

      // Coffee Table (in front of main seating)
      const t1 = toCanvas(-0.82, -0.70);
      const t2 = toCanvas(-0.28,  0.25);
      minimapCtx.fillStyle = '#30363d';
      minimapCtx.fillRect(t1.cx, t1.cz, t2.cx - t1.cx, t2.cz - t1.cz);

      // TV Media Console (East wall)
      const m1 = toCanvas(1.50, -1.45);
      const m2 = toCanvas(1.85,  0.45);
      minimapCtx.fillStyle = '#30363d';
      minimapCtx.fillRect(m1.cx, m1.cz, m2.cx - m1.cx, m2.cz - m1.cz);

      // Square Breakfast Nook Table Shelf (mounted on East wall: X: 1.40 to 1.85, Z: 1.55 to 2.50)
      const bn1 = toCanvas(1.40, 1.55);
      const bn2 = toCanvas(1.85, 2.50);
      minimapCtx.fillStyle = '#21262d';
      minimapCtx.fillRect(bn1.cx, bn1.cz, bn2.cx - bn1.cx, bn2.cz - bn1.cz);
      minimapCtx.strokeStyle = '#8b949e';
      minimapCtx.lineWidth = 1.0;
      minimapCtx.strokeRect(bn1.cx, bn1.cz, bn2.cx - bn1.cx, bn2.cz - bn1.cz);

      // Room Divider Partition Screen in YZ Plane (X = 0.85, Z: 1.55 to 2.55)
      const rd1 = toCanvas(0.85, 1.55);
      const rd2 = toCanvas(0.85, 2.55);
      minimapCtx.strokeStyle = '#d29922';
      minimapCtx.lineWidth = 3.0;
      minimapCtx.beginPath();
      minimapCtx.moveTo(rd1.cx, rd1.cz);
      minimapCtx.lineTo(rd2.cx, rd2.cz);
      minimapCtx.stroke();
      // White plush monkey marker dot on front post of screen (0.85, 1.55)
      minimapCtx.fillStyle = '#f0f6fc';
      minimapCtx.beginPath();
      minimapCtx.arc(rd1.cx, rd1.cz, 3.5, 0, Math.PI * 2);
      minimapCtx.fill();"""

    content = content[:idx_start] + new_minimap_section + content[idx_end:]

    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"Updated {path} successfully.")

if __name__ == "__main__":
    for p in [Path("viewer/model.html"), Path("viewer/index.html")]:
        update_html(p)
